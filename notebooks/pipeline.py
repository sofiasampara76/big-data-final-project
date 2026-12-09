# Databricks notebook source
# MAGIC %md
# MAGIC # Research Landscape pipeline
# MAGIC Run individual stages while developing, or run the bundled job end to end.
# MAGIC Raw data persists in a Unity Catalog volume. No local dataset is required.

# COMMAND ----------
import sys
from pathlib import Path

defaults = {
    "stage": "bootstrap", "catalog": "workspace", "schema": "default",
    "project_root": "", "dataset_id": "", "secret_scope": "research-trends",
    "secret_key": "openalex-api-key", "app_principal": "", "drift_note": "",
    "panel_source_dataset": "",
    "pipeline_run_id": "", "pipeline_job_id": "", "workspace_host": "",
}
for name, default in defaults.items():
    dbutils.widgets.text(name, default)  # noqa: F821
settings = {name: dbutils.widgets.get(name) for name in defaults}  # noqa: F821
root = settings["project_root"]
if not root:
    context_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()  # noqa: F821
    root = "/Workspace" + str(Path(context_path).parent.parent)
sys.path.insert(0, root)

# COMMAND ----------
from research_trends.config import ProjectConfig
from research_trends.openalex import OpenAlexClient, acquire_panel, ingest_works, reuse_panel
from research_trends.spark_pipeline import Pipeline

config = ProjectConfig.load(Path(root) / "config/config.yaml")
if not settings["dataset_id"]:
    raise ValueError("Set dataset_id. Use the same ID to resume; use a new ID for a new frozen dataset.")
run_url = (f"{settings['workspace_host'].rstrip('/')}/jobs/{settings['pipeline_job_id']}/runs/{settings['pipeline_run_id']}"
           if settings["workspace_host"] and settings["pipeline_job_id"] and settings["pipeline_run_id"] else "")
pipeline = Pipeline(spark, settings["catalog"], settings["schema"], settings["dataset_id"], config,  # noqa: F821
                    app_principal=settings["app_principal"], drift_note=settings["drift_note"], run_url=run_url)
stage = settings["stage"]
if stage == "bootstrap":
    pipeline.bootstrap()
elif stage in {"ingest_panel", "ingest_works", "probe"}:
    # The panel/probe can run anonymously. Full cursor extraction requires the secret.
    try:
        key = dbutils.secrets.get(settings["secret_scope"], settings["secret_key"])  # noqa: F821
    except Exception:
        if stage == "ingest_works":
            raise RuntimeError("Create the verified OpenAlex key in the configured secret scope before full extraction") from None
        key = None
    client = OpenAlexClient(key, rate=config.requests_per_second, budget=config.request_budget_usd)
    try:
        if stage == "ingest_panel":
            source_panel = dbutils.widgets.get("panel_source_dataset")  # noqa: F821
            result = (reuse_panel(pipeline.store, source_panel, pipeline.run, config)
                      if source_panel and source_panel != pipeline.run else acquire_panel(client, pipeline.store, pipeline.run, config))
            print({"panel_rows": len(result["records"]), "complete": result["complete"]})
        elif stage == "ingest_works":
            print(ingest_works(client, pipeline.store, pipeline.run, config))
        else:
            response = client.get("/works", {"filter": config.work_filter(config.end_year, case=True),
                                              "per_page": 1, "select": "id"})
            print({"reachable": True, "authenticated": bool(key), "matching_works": response["meta"]["count"]})
    finally:
        client.close()
elif stage == "normalize":
    print(pipeline.normalize())
elif stage == "analyze":
    print({"analytical_fingerprint": pipeline.analyze()})
elif stage == "validate":
    print(pipeline.validate())
elif stage == "publish":
    print(pipeline.publish())
else:
    raise ValueError(f"Unknown pipeline stage: {stage}")
