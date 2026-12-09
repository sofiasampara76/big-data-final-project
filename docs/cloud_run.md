# Verified cloud run

- Dataset: `synevir-release-20261209`.
- Population panel: 101 topics, 1,111 topic-year rows, 1,994,697 represented works.
- Metadata corpus: 100,000 valid records; bounded, not a population census.
- Validation: `{"analytical_tables": true, "complete_extraction": true, "reconciled_counts": true, "unique_work_ids": true, "valid_records": true}`.
- Analytical fingerprint: `7ed8a95337e3dd3b8c80bf548ce3fd710d6f789a24a8dd0b6a51e5b8a144b194`.
- Raw volume: `/Volumes/workspace/default/research_trends_raw/synevir-release-20261209`.
- Pipeline: [completed run](https://dbc-ba2c09c8-8774.cloud.databricks.com/jobs/1020130096899388/runs/265434194533266).
- Explorer: [Research Landscape Explorer](https://research-landscape-synevir-7474643786169745.aws.databricksapps.com).

The completed run includes acquisition, normalization, analysis, validation, publication, and the team's compatibility views. The panel lineage is preserved in cloud manifests. Regenerate this report with `uv run python scripts/export_analysis_report.py --profile research-trends` after a successful published run.
