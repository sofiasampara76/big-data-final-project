# Team progress

Shared checklist updated for the refreshed Databricks release on 2026-12-09. Keep status and code changes in pull requests. The foundation fixture, license, and local collector remain preserved. Actual member ownership and fresh-machine validation still need team confirmation.

## Implemented and verified

- [x] Repository foundation, tracked development fixture, canonical configuration, and AI disclosure.
- [x] Databricks bundle with seven-stage on-demand job and a separately managed Git-backed hosted explorer.
- [x] Cloud raw storage, durable checkpoints, and complete aggregate panel with lineage.
- [x] Separate bounded 100,000-record metadata acquisition in Databricks.
- [x] Original local collector checkpoint repair and interruption/recovery tests.
- [x] Spark normalization, deterministic deduplication, quality flags, and Delta tables.
- [x] Team compatibility views and explicit population versus bounded-entity counting rules.
- [x] Growth indicators, composite, volume baseline, historical evaluation, and threshold sensitivity.
- [x] Streamlit comparisons, ranking explanations, evaluation, examples, and exports.
- [x] Successful seven-stage cloud run and published dataset; see [evidence](cloud_run.md).
- [x] Authorized live explorer verified against the real published dataset.
- [x] Locked dependencies, lint, a CI configuration template, local regression tests, and Spark SQL tests.
- [x] Executive summary, architecture, measured analysis report, product guide, and presentation/demo outline.
- [x] Teammate EDA merged with declining-topic and growth-variability summaries preserved during report regeneration.
- [x] Versioned scoring/evaluation corrections, whole-work graph stability, citation chronology, and tie-preserving comparisons.
- [x] Fresh release `synevir-release-20261209`: 1,994,697 population publications and 100,000 seeded within-year metadata records.
- [x] Nine published table contracts independently verified; source citation counts reconciled; app reads shared graph data through owned views.

## Team review and submission

- [x] Merge the foundation and integrated feature chain into `main`.
- [x] Add the non-Spark GitHub Actions workflow.
- [x] Add the data-quality report.
- [x] Add the fresh-machine validation procedure.
- [ ] Confirm other teammates' workspace/app access and first-use authorization.
- [ ] Have another participant verify setup using `docs/fresh_validation.md` on a fresh machine.
- [ ] Enable repository Actions and configure `main` branch protection using a repository administrator account.
- [ ] Confirm names, contributions, final scope, and repository settings.
- [ ] Prepare slides from the measured findings and rehearse the 15-minute presentation plus Q&A.
- [ ] Review documents against course formatting/page requirements and submit final deliverables.

## Optional extensions

- [x] Topic network (shared classification and citation layers), community/bridging metrics, historical check, explorer tab, tests, and fresh measured results.
- [ ] Growth-classification model beyond the implemented interpretable comparisons.

The separate growth-classification model remains an optional extension and is not required to run the pipeline.
