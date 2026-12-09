from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from research_trends.analysis import (
    EVALUATION_VERSION,
    SCORING_VERSION,
    all_indicators,
    analytic_fingerprint,
    evaluate,
    validate_panel,
)
from research_trends.config import TABLE_PREFIX, VOLUME_NAME, ProjectConfig, dataset_id, identifier
from research_trends.network import network_outputs
from research_trends.openalex import utc_now
from research_trends.storage import FileStore, read_json, write_json


def normalize_frame(bronze, config: ProjectConfig, allowed_topics=None):
    """Serverless-compatible Spark expressions; no RDDs, JVM APIs, or Python UDFs."""
    from pyspark.sql import functions as F
    from pyspark.sql.types import (
        ArrayType,
        BooleanType,
        DoubleType,
        IntegerType,
        LongType,
        StringType,
        StructField,
        StructType,
    )

    entity = StructType([StructField("id", StringType()), StructField("display_name", StringType())])
    topic = StructType([StructField("id", StringType()), StructField("score", DoubleType()),
                        StructField("display_name", StringType()), StructField("subfield", entity)])
    authorship = StructType([StructField("author", entity), StructField("institutions", ArrayType(entity))])
    schema = StructType([
        StructField("id", StringType()), StructField("doi", StringType()),
        StructField("display_name", StringType()), StructField("publication_year", IntegerType()),
        StructField("title", StringType()),
        StructField("publication_date", StringType()), StructField("type", StringType()),
        StructField("is_retracted", BooleanType()), StructField("primary_topic", topic),
        StructField("topics", ArrayType(topic)), StructField("referenced_works", ArrayType(StringType())),
        StructField("cited_by_count", LongType()), StructField("updated_date", StringType()),
        StructField("authorships", ArrayType(authorship)),
    ])
    source = bronze.withColumn("source", F.from_json("raw_json", schema))
    doi = F.regexp_replace(F.lower(F.trim(F.col("source.doi"))), r"^https?://(?:dx\.)?doi\.org/", "")
    doi_valid = doi.rlike(r"^10\.\d{4,9}/\S+$")
    title = F.coalesce(F.col("source.display_name"), F.col("source.title"))
    first_topic = F.try_element_at(F.col("source.topics"), F.lit(1))
    primary_id = F.coalesce(F.col("source.primary_topic.id"), first_topic.id)
    authorships = F.coalesce(F.col("source.authorships"), F.array().cast(ArrayType(authorship)))
    assignments = F.coalesce(F.col("source.topics"), F.array().cast(ArrayType(topic)))
    source = source.select(
        "dataset_id", "raw_json", F.sha2("raw_json", 256).alias("record_hash"),
        F.regexp_extract("source.id", r"^(?:https://openalex\.org/)?(W\d+)$", 1).alias("work_id"),
        F.when(doi_valid, doi).alias("doi"), F.trim(title).alias("title"),
        F.col("source.publication_year").alias("year"),
        F.col("source.publication_date").alias("publication_date"), F.col("source.type").alias("type"),
        F.coalesce(F.col("source.is_retracted"), F.lit(False)).alias("is_retracted"),
        F.regexp_extract(primary_id, r"^(?:https://openalex\.org/)?(T\d+)$", 1).alias("topic_id"),
        F.col("source.primary_topic.score").alias("topic_score"),
        F.array_distinct(F.filter(F.transform(F.coalesce(F.col("source.topics"), F.array().cast(ArrayType(topic))),
                                            lambda t: F.regexp_extract(t.id, r"(T\d+)$", 1)),
                                  lambda t: t != "")).alias("topic_ids"),
        F.array_distinct(F.filter(F.transform(F.coalesce(F.col("source.referenced_works"), F.array().cast("array<string>")),
                                            lambda w: F.regexp_extract(w, r"^(?:https://openalex\.org/)?(W\d+)$", 1)),
                                  lambda w: w != "")).alias("referenced_works"),
        F.when(F.col("source.cited_by_count") >= 0, F.col("source.cited_by_count")).alias("cited_by_count"),
        F.col("source.updated_date").alias("source_updated_at"),
        F.array_distinct(F.filter(F.transform(authorships, lambda a: F.regexp_extract(a.author.id, r"(A\d+)$", 1)),
                                  lambda a: a.isNotNull() & (a != ""))).alias("author_ids"),
        F.array_distinct(F.filter(F.flatten(F.transform(authorships, lambda a: F.transform(
            F.coalesce(a.institutions, F.array().cast(ArrayType(entity))),
            lambda i: F.regexp_extract(i.id, r"(I\d+)$", 1)))), lambda i: i.isNotNull() & (i != ""))).alias("institution_ids"),
        F.transform(assignments, lambda t: F.struct(
            F.regexp_extract(t.id, r"(T\d+)$", 1).alias("topic_id"), t.display_name.alias("topic_name"),
            F.regexp_extract(t.subfield.id, r"(\d+)$", 1).alias("subfield_id"), t.subfield.display_name.alias("subfield"),
            t.score.alias("score"), (t.id == primary_id).alias("is_primary"))).alias("topic_assignments"),
        F.filter(F.array(
            F.when(F.col("source.doi").isNull() | (F.trim("source.doi") == ""), F.lit("missing_doi")),
            F.when(F.col("source.doi").isNotNull() & ~F.coalesce(doi_valid, F.lit(False)), F.lit("invalid_doi")),
            F.when(title.isNull() | (F.trim(title) == ""), F.lit("missing_title")),
            F.when(F.col("source.primary_topic.id").isNull() & first_topic.id.isNotNull(), F.lit("primary_topic_inferred_from_order")),
            F.when(F.col("source.cited_by_count") < 0, F.lit("negative_citation_count")),
        ), lambda flag: flag.isNotNull()).alias("quality_flags"),
    )
    exclusion = (F.when(F.col("work_id").isNull() | (F.col("work_id") == ""), "invalid_work_id")
                 .when(F.col("year").isNull() | ~F.col("year").between(config.start_year, config.end_year), "invalid_year")
                 .when(F.col("topic_id").isNull() | ~F.col("topic_id").isin(list(allowed_topics or config.case_topics)), "outside_topic_scope")
                 .when(F.col("type").isNull() | ~F.col("type").isin(list(config.work_types)), "excluded_type"))
    if config.exclude_retracted:
        exclusion = exclusion.when(F.col("is_retracted"), "currently_retracted")
    return source.withColumn("exclusion_reason", exclusion.otherwise(F.lit(None).cast("string")))


def deduplicate_frame(normalized):
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    window = Window.partitionBy("dataset_id", "work_id").orderBy(
        F.to_timestamp("source_updated_at").desc_nulls_last(), F.col("record_hash").desc())
    return (normalized.filter(F.col("exclusion_reason").isNull())
            .withColumn("_row", F.row_number().over(window)).filter("_row = 1")
            .drop("_row", "raw_json", "exclusion_reason"))


def frame_from_pandas(spark, frame: pd.DataFrame):
    """Explicit schema also handles empty frames and columns containing only nulls."""
    from pyspark.sql.types import BooleanType, DoubleType, LongType, StringType, StructField, StructType

    fields, converters = [], {}
    for name in frame.columns:
        dtype = frame[name].dtype
        if pd.api.types.is_bool_dtype(dtype):
            kind, convert = BooleanType(), bool
        elif pd.api.types.is_integer_dtype(dtype):
            kind, convert = LongType(), int
        elif pd.api.types.is_numeric_dtype(dtype):
            kind, convert = DoubleType(), float
        else:
            kind, convert = StringType(), str
        fields.append(StructField(name, kind, True))
        converters[name] = convert
    records = [{name: None if pd.isna(value) else converters[name](value) for name, value in row.items()}
               for row in frame.to_dict("records")]
    if not records:
        from pyspark.sql import functions as F

        return spark.range(0).select(*[F.lit(None).cast(field.dataType).alias(field.name) for field in fields])
    return spark.createDataFrame(pd.DataFrame(records, columns=frame.columns), StructType(fields))


def topic_pairs_frame(silver, partitions=()):
    """Annual topic-pair counts in Spark; same output as ``network.pair_counts``.

    Co-assignment pairs are unordered topics on one work. Citation pairs link the primary
    topic of a citing work to that of a cited work, when both works are in the corpus.
    """
    from pyspark.sql import functions as F

    co = (silver.select(*partitions, "year", F.explode("topic_ids").alias("source"), "topic_ids", "work_id")
          .select(*partitions, "work_id", "year", "source", F.explode("topic_ids").alias("target"))
          .filter(F.col("source") < F.col("target")).distinct()
          .groupBy(*partitions, "year", "source", "target").agg(F.count("*").alias("works"))
          .withColumn("layer", F.lit("co_assignment")))
    citation = (citation_links_frame(silver, partitions)
                 .filter(F.col("cited_year") <= F.col("year"))
                 .groupBy(*partitions, "year", "source", "target").agg(F.count("*").alias("works"))
                .withColumn("layer", F.lit("citation")))
    return co.unionByName(citation).select(*partitions, "layer", "source", "target", F.col("year").cast("long"),
                                           F.col("works").cast("long"))


def citation_links_frame(silver, partitions=()):
    """Keep both endpoint years until chronology is checked and its exclusions counted."""
    from pyspark.sql import functions as F

    cited = silver.select(*partitions, F.col("work_id").alias("cited_id"), F.col("topic_id").alias("target"),
                          F.col("year").alias("cited_year"))
    return (silver.select(*partitions, "work_id", "year", F.col("topic_id").alias("source"),
                          F.explode("referenced_works").alias("cited_id")).distinct()
            .join(cited, [*partitions, "cited_id"]).filter(F.col("source") != F.col("target")))


def sampled_topic_pairs_frame(silver, samples=20, seed=0):
    """Whole-work half samples in Spark; only aggregated pair counts reach the driver."""
    from pyspark.sql import functions as F

    sample_ids = silver.sparkSession.range(samples).select(F.col("id").cast("int").alias("sample_id"))
    works = silver.select("work_id", "year", "topic_id", "topic_ids", "referenced_works").crossJoin(sample_ids)
    digest = F.sha2(F.concat_ws(":", F.lit(str(seed)), F.col("sample_id"), F.col("work_id")), 256)
    works = works.filter(F.conv(F.substring(digest, -1, 1), 16, 10).cast("long") % 2 == 0)
    return (topic_pairs_frame(works, partitions=("sample_id",))
            .groupBy("sample_id", "layer", "source", "target").agg(F.sum("works").alias("works"))
            .withColumn("year", F.lit(0).cast("long")))


def topic_names_frame(silver):
    """One display name per topic seen in any assignment, including topics outside the field."""
    from pyspark.sql import functions as F

    return (silver.select(F.explode("topic_assignments").alias("t"))
            .select(F.col("t.topic_id").alias("topic_id"), F.col("t.topic_name").alias("topic_name"),
                    F.col("t.subfield_id").alias("subfield_id"), F.col("t.subfield").alias("subfield_name"))
            .filter("topic_id IS NOT NULL AND topic_id != ''")
            .groupBy("topic_id").agg(F.min("topic_name").alias("topic_name"), F.min("subfield_id").alias("subfield_id"),
                                     F.min("subfield_name").alias("subfield_name")))


class Pipeline:
    def __init__(self, spark, catalog: str, schema: str, run: str, config: ProjectConfig,
                 *, app_principal: str = "", drift_note: str = "", run_url: str = ""):
        self.spark, self.config, self.run = spark, config, dataset_id(run)
        self.namespace = f"{identifier(catalog)}.{identifier(schema)}"
        self.catalog, self.schema = catalog, schema
        self.volume = f"/Volumes/{catalog}/{schema}/{VOLUME_NAME}"
        self.store = FileStore(self.volume)
        self.app_principal, self.drift_note = app_principal, drift_note.strip()
        self.run_url = run_url

    def table(self, name: str) -> str:
        return f"{self.namespace}.{identifier(TABLE_PREFIX + name)}"

    def bootstrap(self):
        if not self.spark.catalog.databaseExists(f"{self.catalog}.{self.schema}"):
            self.spark.sql(f"CREATE SCHEMA IF NOT EXISTS {self.namespace}")
        self.spark.sql(f"CREATE VOLUME IF NOT EXISTS {self.namespace}.{VOLUME_NAME}")
        self.spark.sql(f"CREATE TABLE IF NOT EXISTS {self.table('dataset_releases')} "
                       "(dataset_id STRING, published_at STRING, fingerprint STRING, manifest_json STRING) USING DELTA")

    def write(self, name: str, frame):
        from pyspark.sql import functions as F

        if self.spark.table(self.table("dataset_releases")).where(f"dataset_id = '{self.run}'").limit(1).count():
            raise ValueError("Published datasets are immutable. Use a new dataset_id for changed data or code.")
        if "dataset_id" not in frame.columns:
            frame = frame.withColumn("dataset_id", F.lit(self.run))
        (frame.write.format("delta").mode("overwrite").partitionBy("dataset_id")
         .option("replaceWhere", f"dataset_id = '{self.run}'").option("mergeSchema", "true").saveAsTable(self.table(name)))

    def read(self, name: str):
        return self.spark.table(self.table(name)).where(f"dataset_id = '{self.run}'")

    def normalize(self):
        manifest = read_json(self.store, f"{self.run}/works_manifest.json")
        if not manifest["complete"] or manifest["sample"]:
            raise ValueError("Sample or incomplete extraction cannot enter the full-data publishing pipeline")
        from pyspark.sql import functions as F
        bronze = (self.spark.read.option("recursiveFileLookup", "true").text(f"{self.volume}/{self.run}/works")
                  .withColumnRenamed("value", "raw_json").withColumn("dataset_id", F.lit(self.run)))
        self.write("bronze_works", bronze)
        panel = read_json(self.store, f"{self.run}/panel/complete.json")
        allowed = [t["id"].rsplit("/", 1)[-1] for t in panel["topics"]] if self.config.collection_mode == "bounded" else None
        normalized = normalize_frame(self.read("bronze_works"), self.config, allowed)
        self.write("silver_rejected", normalized.filter(F.col("exclusion_reason").isNotNull()))
        self.write("silver_works", deduplicate_frame(normalized))
        silver = self.read("silver_works")
        read_count = self.read("bronze_works").count()
        if read_count != manifest["records"]:
            raise ValueError("Bronze record count disagrees with committed ingestion manifest")
        rejected = self.read("silver_rejected").count()
        retained = silver.count()
        if retained == 0:
            raise ValueError("No valid publications remain")
        quality = {"dataset_id": self.run, "read": read_count, "retained": retained, "rejected": rejected,
                   "collection_mode": self.config.collection_mode,
                   "population_complete": manifest.get("population_complete", True),
                   "selection": manifest.get("selection", "complete case-topic extraction"),
                   "duplicates_removed": read_count - rejected - retained,
                   "missing_doi": silver.filter("doi IS NULL").count(),
                   "duplicate_doi_groups": silver.filter("doi IS NOT NULL").groupBy("doi").count().filter("count > 1").count(),
                   "missing_title": silver.filter("title IS NULL OR title = ''").count()}
        write_json(self.store, f"{self.run}/quality.json", quality)
        return quality

    def analyze(self):
        from pyspark.sql import functions as F

        panel_data = read_json(self.store, f"{self.run}/panel/complete.json")
        if not panel_data.get("complete") or panel_data["config_fingerprint"] != self.config.fingerprint:
            raise ValueError("Missing or incompatible completed panel")
        panel = pd.DataFrame(panel_data["records"])
        expected_topics = {t["id"].rsplit("/", 1)[-1] for t in panel_data["topics"]}
        validate_panel(panel, self.config, expected_topics)
        topic_rows = [{"topic_id": t["id"].rsplit("/", 1)[-1], "topic_name": t["display_name"],
                       "description": t.get("description", ""), "subfield_name": t["subfield"]["display_name"],
                       "subfield_id": t["subfield"]["id"].rsplit("/", 1)[-1],
                       "is_case_study": t["id"].rsplit("/", 1)[-1] in self.config.case_topics}
                      for t in panel_data["topics"]]
        outputs = {"gold_topic_year": panel, "gold_indicators": all_indicators(panel, self.config),
                   "gold_evaluation": evaluate(panel, self.config), "dim_topics": pd.DataFrame(topic_rows)}
        for name, frame in outputs.items():
            self.write(name, frame_from_pandas(self.spark, frame))
        counts = self.read("silver_works").groupBy("topic_id", "year").count().toPandas()
        silver = self.read("silver_works")
        metadata = silver.groupBy("topic_id", "year").agg(F.count("*").alias("n_metadata_works"))
        for array_column, result_column in (("author_ids", "n_authors"), ("institution_ids", "n_institutions")):
            distinct = (silver.select("topic_id", "year", F.explode(array_column).alias("entity_id"))
                        .groupBy("topic_id", "year").agg(F.countDistinct("entity_id").alias(result_column)))
            metadata = metadata.join(distinct, ["topic_id", "year"], "left")
        self.write("gold_metadata_topic_year", metadata.fillna({"n_authors": 0, "n_institutions": 0}))
        expected = panel[["topic_id", "year", "n"]] if self.config.collection_mode == "bounded" else panel[panel.topic_id.isin(self.config.case_topics)][["topic_id", "year", "n"]]
        reconciliation = expected.merge(counts, on=["topic_id", "year"], how="left").fillna({"count": 0})
        reconciliation["difference"] = reconciliation["count"].astype(int) - reconciliation.n
        self.write("gold_reconciliation", frame_from_pandas(self.spark, reconciliation))
        outputs["gold_reconciliation"] = reconciliation
        # Pair aggregation runs in Spark; only the small topic-pair table reaches the driver.
        pairs = topic_pairs_frame(silver).toPandas()
        names = topic_names_frame(silver).toPandas()
        sampled_pairs = sampled_topic_pairs_frame(silver).toPandas()
        future_citations = citation_links_frame(silver).filter(F.col("cited_year") > F.col("year")).count()
        network = network_outputs(pairs, names, panel, self.config, sampled_pairs=sampled_pairs)
        for name, frame in network.items():
            self.write(name, frame_from_pandas(self.spark, frame))
        outputs.update(network)
        fingerprint = analytic_fingerprint(outputs)
        code_hash = hashlib.sha256()
        for source in sorted(Path(__file__).parent.glob("*.py")):
            code_hash.update(source.name.encode())
            code_hash.update(source.read_bytes())
        write_json(self.store, f"{self.run}/analysis_manifest.json", {
            "dataset_id": self.run, "fingerprint": fingerprint, "computed_at": utc_now(),
            "fingerprint_version": "numeric-canonical-v2",
            "scoring_version": SCORING_VERSION, "evaluation_version": EVALUATION_VERSION,
            "network_quality": {"future_citations_excluded": int(future_citations)},
            "pipeline_run_url": self.run_url,
            "tables": {name: {"name": name, "rows": len(frame), "columns": sorted(frame.columns),
                              "fingerprint": analytic_fingerprint({name: frame})} for name, frame in outputs.items()},
            "config": asdict(self.config), "panel_topics": panel.topic_id.nunique(),
            "panel_works": int(panel.n.sum()), "source_completed_at": panel_data["completed_at"],
            "case_count_differences": int((reconciliation.difference != 0).sum()),
            "coverage_exceeds_population": int((reconciliation.difference > 0).sum()),
            "metadata_records": int(counts['count'].sum()), "collection_mode": self.config.collection_mode,
            "metadata_selection": self.config.metadata_selection, "sampling_seed": self.config.sampling_seed,
            "population_complete": self.config.collection_mode == "complete_cases", "code_fingerprint": code_hash.hexdigest()})
        return fingerprint

    def validate(self):
        quality = read_json(self.store, f"{self.run}/quality.json")
        manifest = read_json(self.store, f"{self.run}/analysis_manifest.json")
        works = read_json(self.store, f"{self.run}/works_manifest.json")
        panel_data = read_json(self.store, f"{self.run}/panel/complete.json")
        expected_topics = {t["id"].rsplit("/", 1)[-1] for t in panel_data["topics"]}
        validate_panel(self.read("gold_topic_year").drop("dataset_id").toPandas(), self.config, expected_topics)
        from research_trends.data_access import validate_table

        frames = {}
        for name, expected in manifest.get("tables", {}).items():
            frame = self.read(name).toPandas()
            validate_table(frame, self.run, expected)
            frames[name] = frame[expected["columns"]]
        checks = {"complete_extraction": works["complete"] and not works["sample"],
                  "valid_records": quality["retained"] > 0 and quality["rejected"] == 0,
                  "analytical_tables": bool(frames) and analytic_fingerprint(frames) == manifest["fingerprint"],
                  "unique_work_ids": self.read("silver_works").groupBy("work_id").count().filter("count > 1").count() == 0,
                  "reconciled_counts": ((manifest["coverage_exceeds_population"] == 0) if self.config.collection_mode == "bounded"
                                         else manifest["case_count_differences"] == 0) or bool(self.drift_note)}
        report = {"dataset_id": self.run, "checks": checks, "passed": all(checks.values()),
                  "drift_note": self.drift_note, "checked_at": utc_now(), "quality": quality}
        write_json(self.store, f"{self.run}/validation.json", report)
        if not report["passed"]:
            raise ValueError(f"Validation failed: {[name for name, ok in checks.items() if not ok]}")
        return report

    def publish(self):
        self.validate()  # Re-check at the publication boundary, not only in a preceding task.
        manifest = read_json(self.store, f"{self.run}/analysis_manifest.json")
        manifest["validation"] = read_json(self.store, f"{self.run}/validation.json")
        existing = self.spark.table(self.table("dataset_releases")).where(f"dataset_id = '{self.run}'").collect()
        if existing:
            if existing[0].fingerprint != manifest["fingerprint"]:
                raise ValueError("A published dataset ID cannot be replaced with different analytical results")
            return manifest
        from research_trends.contracts import contract_views

        views = contract_views(self.namespace)
        for name, query in views.items():
            self.spark.sql(f"CREATE OR REPLACE VIEW {self.table(name)} AS {query}")
        if self.app_principal:
            principal = self.app_principal.replace("`", "``")
            # The existing Free Edition workspace catalog/default schema grant
            # USE to workspace principals. The owner of this project's tables
            # can grant SELECT without needing catalog-level grant authority.
            for name in ("dataset_releases", "dim_topics", "gold_topic_year", "gold_indicators", "gold_evaluation", "gold_reconciliation", "gold_metadata_topic_year", "gold_topic_pairs", "gold_network_nodes",
                         "gold_network_evaluation", "gold_network_history", "silver_works", *views):
                self.spark.sql(f"GRANT SELECT ON TABLE {self.table(name)} TO `{principal}`")
        # Grant failures cannot expose a new release. The single Delta append is
        # the visibility boundary; never replace a shared 'current' directory.
        row = pd.DataFrame([{"dataset_id": self.run, "published_at": utc_now(), "fingerprint": manifest["fingerprint"],
                             "manifest_json": json.dumps(manifest, sort_keys=True)}])
        frame_from_pandas(self.spark, row).write.format("delta").mode("append").saveAsTable(self.table("dataset_releases"))
        return manifest
