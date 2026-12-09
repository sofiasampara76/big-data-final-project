import json
import os
import sys

import pytest

from research_trends.config import ProjectConfig

pytestmark = pytest.mark.spark


@pytest.fixture(scope="module")
def spark():
    pyspark = pytest.importorskip("pyspark")
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
    os.environ["SPARK_LOCAL_IP"] = "127.0.0.1"
    session = (pyspark.sql.SparkSession.builder.master("local[2]").appName("research-trends-tests")
               .config("spark.ui.enabled", "false").config("spark.driver.memory", "2g")
               .config("spark.sql.execution.arrow.pyspark.enabled", "true")
               .config("spark.sql.shuffle.partitions", "2").getOrCreate())
    yield session
    session.stop()


def test_normalization_and_deduplication(spark):
    from research_trends.spark_pipeline import deduplicate_frame, normalize_frame

    base = {"id": "https://openalex.org/W1", "doi": None, "display_name": " Test ",
            "publication_year": 2020, "type": "article", "primary_topic": {"id": "https://openalex.org/T10028", "score": .9},
            "topics": [{"id": "https://openalex.org/T10028", "score": .9}, {"id": "https://openalex.org/T10181", "score": .1}],
            "referenced_works": ["https://openalex.org/W2", "https://openalex.org/W2", "invalid"],
            "cited_by_count": 20, "updated_date": "2026-01-01T00:00:00Z"}
    newer = {**base, "updated_date": "2026-02-01T00:00:00Z", "cited_by_count": 25}
    invalid = {**base, "id": "bad"}
    old = {**base, "id": "W9", "publication_year": 1900}
    from pyspark.sql import functions as F

    # SQL literals avoid Windows Python-worker startup, which is unrelated to
    # the production serverless SQL expressions under test.
    frames = [spark.range(1).select(F.lit("run-test").alias("dataset_id"), F.lit(json.dumps(w)).alias("raw_json"))
              for w in (base, newer, invalid, old)]
    raw = frames[0]
    for frame in frames[1:]:
        raw = raw.unionByName(frame)
    normalized = normalize_frame(raw, ProjectConfig())
    reasons = [row.exclusion_reason for row in normalized.collect()]
    assert reasons.count("invalid_work_id") == 1
    assert reasons.count("invalid_year") == 1
    result = deduplicate_frame(normalized).collect()
    assert len(result) == 1
    row = result[0]
    assert row.work_id == "W1" and row.cited_by_count == 25
    assert row.referenced_works == ["W2"]
    assert len(row.topic_ids) == 2  # One publication, even when assigned multiple topics.
    assert "missing_doi" in row.quality_flags


def test_empty_and_all_null_pandas_columns(spark):
    import pandas as pd

    from research_trends.spark_pipeline import frame_from_pandas

    frame = pd.DataFrame({"topic_id": ["T1"], "rank": pd.Series([pd.NA], dtype="Int64"), "score": [float("nan")]})
    row = frame_from_pandas(spark, frame).collect()[0]
    assert row.rank is None and row.score is None
    assert frame_from_pandas(spark, frame.iloc[:0]).count() == 0


def test_spark_topic_pairs_match_pandas(spark):
    import pandas as pd

    from research_trends.network import pair_counts, sampled_pair_counts
    from research_trends.spark_pipeline import sampled_topic_pairs_frame, topic_pairs_frame

    works = pd.DataFrame([
        {"work_id": "W1", "year": 2018, "topic_id": "T1", "topic_ids": ["T1", "T2", "TX"], "referenced_works": ["W3"]},
        {"work_id": "W2", "year": 2020, "topic_id": "T2", "topic_ids": ["T2", "T3"], "referenced_works": ["W1", "W9"]},
        {"work_id": "W3", "year": 2022, "topic_id": "T3", "topic_ids": ["T3", "T1"], "referenced_works": ["W2", "W3"]},
    ])
    values = ", ".join(
        f"('{w.work_id}', {w.year}, '{w.topic_id}', array({', '.join(repr(t) for t in w.topic_ids)}), "
        f"array({', '.join(repr(r) for r in w.referenced_works)}))" for w in works.itertuples())
    silver = spark.sql(f"SELECT col1 AS work_id, col2 AS year, col3 AS topic_id, col4 AS topic_ids, "
                       f"CAST(col5 AS ARRAY<STRING>) AS referenced_works FROM VALUES {values}")
    columns = ["layer", "source", "target", "year", "works"]
    spark_pairs = topic_pairs_frame(silver).toPandas()[columns].sort_values(columns).reset_index(drop=True)
    expected = pair_counts(works)[columns].sort_values(columns).reset_index(drop=True)
    pd.testing.assert_frame_equal(spark_pairs, expected, check_dtype=False)
    assert not ((spark_pairs.layer == "citation") & (spark_pairs.year == 2018)).any()
    sample_columns = ["sample_id", *columns]
    actual = sampled_topic_pairs_frame(silver, samples=3).toPandas()[sample_columns].sort_values(sample_columns).reset_index(drop=True)
    expected = sampled_pair_counts(works, samples=3)[sample_columns].sort_values(sample_columns).reset_index(drop=True)
    pd.testing.assert_frame_equal(actual, expected, check_dtype=False)


def test_published_fingerprint_survives_sql_round_trip(spark):
    import pandas as pd

    from research_trends.analysis import analytic_fingerprint
    from research_trends.data_access import validate_table
    from research_trends.spark_pipeline import frame_from_pandas

    frame = pd.DataFrame({"topic_id": ["T1", "T2"], "rank": pd.Series([1, None], dtype="Int64"),
                          "score": [.25, float("nan")], "eligible": [True, False]})
    expected = {"name": "gold_indicators", "rows": 2, "columns": list(frame.columns),
                "fingerprint": analytic_fingerprint({"gold_indicators": frame})}
    returned = frame_from_pandas(spark, frame).toPandas().assign(dataset_id="release")
    validate_table(returned, "release", expected)
