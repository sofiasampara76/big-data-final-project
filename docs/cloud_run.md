# Verified cloud run

- Dataset: `synevir-integration-20261208`.
- Population panel: 101 topics, 1,111 topic-year rows, 1,991,379 represented works.
- Metadata corpus: 100,000 valid records; bounded, not a population census.
- Validation: `{"complete_extraction": true, "reconciled_counts": true, "unique_work_ids": true, "valid_records": true}`.
- Analytical fingerprint: `20a3d0a68645041002c05284c1a528e38917ea9e3897d89ad82e0c6b40af4340`.
- Raw volume: `/Volumes/workspace/default/research_trends_raw/synevir-integration-20261208`.
- Pipeline: [successful end-to-end run](https://dbc-ba2c09c8-8774.cloud.databricks.com/jobs/1020130096899388/runs/853594980848336?o=7474643786169745).
- Explorer: [Research Landscape Explorer](https://research-landscape-synevir-7474643786169745.aws.databricksapps.com).

The completed run includes acquisition, normalization, analysis, validation, publication, and the team's compatibility views. The panel lineage is preserved in cloud manifests. Regenerate this report with `uv run python scripts/export_analysis_report.py --profile research-trends` after a successful published run.
