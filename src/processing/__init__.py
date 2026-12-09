"""Processing interfaces shared with the Databricks job."""
from research_trends.spark_pipeline import Pipeline, deduplicate_frame, normalize_frame

__all__ = ["Pipeline", "deduplicate_frame", "normalize_frame"]
