# Scientific Research Landscape Explorer

Team Synevir's Track 1 project studies research attention in Artificial Intelligence and Computer Vision, 2015–2025. It combines a complete annual topic-count panel with a separate bounded publication-metadata corpus, then compares interpretable growth indicators in a Databricks-hosted Streamlit explorer.

## Two datasets, two purposes

| Dataset | Purpose | Counting rule |
|---|---|---|
| Complete annual panel | Publication trends, field shares, rankings, retrospective evaluation | All qualifying works in the selected subfields, one primary topic per work |
| Bounded metadata corpus | Cleaning, publication examples, authors/institutions, citation-edge exploration | Up to 100,000 works, allocated across years; not a representative population sample |

**Never estimate annual growth from the bounded corpus's capped yearly totals.** The annual panel is acquired independently through OpenAlex aggregates. The tracked 5,000-work sample is an explicitly nonrepresentative development fixture.

The canonical settings are in [`config/config.yaml`](config/config.yaml). Core scope: subfields `1702` and `1707`; years 2015–2025; articles, reviews, preprints, and conference papers; currently retracted records excluded. The frozen taxonomy determines panel membership. Eight configured case-study topics support illustrations; the statistical comparison includes every topic in the two subfields.

## Databricks deployment

Review fixes on this branch use [the frozen evaluation protocol](docs/evaluation_protocol.md): relative growth
is the primary ranking, the original composite is legacy, and the 50/50 candidate is exploratory. Release
`synevir-release-20261209` is published and deployed: 101 topics, 1,111 topic-year rows, 1,994,697 population
publications and 100,000 metadata records. [Cloud evidence](docs/cloud_run.md) and the regenerated
[analysis report](docs/analysis_report.md) identify the dataset and measurements.

The normal pipeline stores datasets, checkpoints, logs, and results in Databricks. No permanent local data storage is required.

Requirements: Python 3.12, [uv](https://docs.astral.sh/uv/), the [Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/install), and access to the shared workspace.

```powershell
uv sync --locked --group dev
databricks auth login --host https://dbc-ba2c09c8-8774.cloud.databricks.com --profile research-trends
databricks bundle validate --profile research-trends --var warehouse_id=3d8c7f41b04e5c53
databricks bundle deploy --profile research-trends --var warehouse_id=3d8c7f41b04e5c53
databricks bundle run research_pipeline --profile research-trends --var warehouse_id=3d8c7f41b04e5c53
databricks apps deploy research-landscape-synevir --git-branch main --profile research-trends
```

The job runs `bootstrap → ingest_panel → ingest_works → normalize → analyze → validate → publish`. It acquires a fresh annual panel by default. To reuse a retained panel explicitly, set `panel_source_dataset`; population definitions must match. Cloud metadata is selected randomly within each year using seed 42 and durable page checkpoints. Every new run gets a new dataset ID by default. Use the same ID only to resume an unpublished run:

```powershell
databricks bundle run research_pipeline --profile research-trends --var warehouse_id=3d8c7f41b04e5c53 --params dataset_id=your-unpublished-dataset
```

To repair a failed task after deployment, pass the original `dataset_id` explicitly in the repair's job parameters
and rerun only the failed task. The job's default dataset name can otherwise resolve differently during repair.
If publication fails with MANAGE on a teammate-owned graph table, use the included app read views; publication
grants SELECT on those owned views while preserving the shared tables and their ownership.

Create the `research-trends` secret scope and save a verified OpenAlex key as `openalex-api-key`. The pipeline retrieves it through `dbutils.secrets`; the explorer never needs this key. Never put keys in source files, notebooks, job parameters, PRs, or logs. On the configured development computer, `scripts/configure_secret.py` provides an interactive masked prompt. Elsewhere use Databricks secret-management tools.

### Cloud objects

- Catalog/schema: `workspace.default` (this account cannot create new schemas).
- Raw volume: `/Volumes/workspace/default/research_trends_raw`.
- Managed tables and compatibility views: `workspace.default.research_trends_*`.
- Job: **Research Landscape - ingest, analyze, validate, publish**.
- App: **research-landscape-synevir**, using the existing SQL warehouse.

The prefix isolates this project from other work in the shared schema. [`docs/data_contract.md`](docs/data_contract.md) lists public interfaces. App reads are pinned to a published dataset ID; failed or partial runs do not replace the displayed dataset. Published datasets are immutable.

The explorer deploys directly from the public GitHub repository and `main` after integration changes are reviewed. Commit and push app changes before deploying. The `databricks apps deploy ... --git-branch main ...` command above or the app Overview page's **Deploy → From Git** pulls the selected branch and records its resolved commit. To deploy an exact revision, use `databricks apps deploy research-landscape-synevir --git-commit <sha> --profile research-trends`.

The root `app.yaml` defines the Streamlit command and `workspace.default` data location for UI/API deployments. For another catalog/schema, update these environment values as well as the bundle variables. The app uses `pyproject.toml`, `uv.lock`, and `.python-version` for the Python 3.12 environment. The optional pip export is named `requirements-local.txt` so Apps selects the locked uv environment. Update dependencies through `uv`, regenerate that export if needed, then commit, push and deploy.

Deployments are manual: GitHub auto-deploy on push requires a private repository, whereas this repository is public. See [Databricks Git deployment](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/deploy). The bundle manages the notebook job; the existing Git-backed app is managed through Databricks Apps and deployed with the explicit `apps deploy` command. This avoids the current API restriction on setting a manual `git_source` during bundle app updates. The app was unbound from bundle state without deleting or recreating it; its service-principal client ID is the bundle's `app_principal` variable. Notebook job files continue to synchronize through the bundle; app deployment does not start acquisition or change the published dataset. After review and required checks pass, merge the PR into `main`, then deploy `main` to update the live app.

These commands target the team's existing workspace and app. If provisioning a separate workspace, create a Git-backed app first, add the `sql-warehouse` resource with CAN_USE, and set `app_principal` to its service-principal client ID before running the pipeline. App users need CAN_USE; the repository link alone does not grant app access.

## Analysis

The latest three publication years are compared with the preceding three years. Indicators measure log publication growth, growth relative to the field, and acceleration in annual log counts. Rankings require complete history and at least 100 recent publications. Relative growth is primary. The original three-percentile composite is retained as legacy because it duplicates the growth ordering; a 50/50 relative-growth–acceleration candidate is exploratory.

A topic network from the metadata corpus links topics that share works (co-assignment) or cite each other. Louvain communities, the participation coefficient, betweenness, and the share of links outside the field describe whether a topic sits inside one research community or across boundaries. A historical check rebuilds the network at each cutoff and compares these positions with later share change, with and without accounting for growth.

Historical cutoffs 2020–2023 use a two-year outcome horizon, Spearman correlation, and top-ten overlap. Volume and publication growth alone serve as baselines. Sensitivity thresholds are 50, 100, and 200 recent publications. Current citation totals never enter historical features.

These are **retrospective experiments under a frozen current taxonomy**, not historical database reconstructions or forecasts of scientific importance.

## Local run with real OpenAlex data

No Databricks access is needed. The script fetches the complete topic-year panel (OpenAlex aggregate counts) and a seeded random sample of works per year, then computes the same indicators, evaluation, and topic network. No API key is required for the default size; about 130 requests cost roughly $0.015 of OpenAlex's shared free daily budget.

```powershell
uv run python scripts/build_local_dataset.py --per-year 2000
$env:RESEARCH_LOCAL_DIR = 'data/local/local-openalex'
uv run streamlit run app.py
```

Files go to the git-ignored `data/local/`. The random sample differs from the cloud corpus, so network numbers can differ from a cloud release; panel trends and indicators match it up to OpenAlex updates.

## Tests and development preview

```powershell
uv run ruff check .
uv run pytest -m "not spark"
# Optional SQL-expression tests require Java 17+.
uv sync --group dev --group spark-test
uv run pytest -m spark
# Explicit synthetic preview: not OpenAlex findings.
$env:RESEARCH_DEMO = '1'
uv run streamlit run app.py
```

Tests cover temporal isolation, panel integrity, bounded-corpus labeling, quota/retry handling, checkpoint interruption/recovery, Spark normalization, and UI states. `.github/workflows/checks.yml` runs Ruff and the non-Spark test suite for pushes and pull requests. Workflow execution is controlled by repository Actions settings and requires branch protection to be configured by a repository administrator.

The original local collector remains an optional fallback:

```powershell
Copy-Item .env.example .env
# Configure a real OPENALEX_MAILTO and OPENALEX_API_KEY locally.
uv run python -m src.ingestion --limit 100000
```

Its checkpoint advances only after all buffered records have been saved. Old unversioned checkpoints require a separate fresh output directory; different scopes cannot silently share a checkpoint. For the normal cloud workflow use the bundled job. If external ingestion is necessary, `research-trends external-ingest --volume-root ... --dataset-id ...` uploads batches directly into the cloud volume.

## Project layout

```text
config/config.yaml      Canonical scope, ingestion, and analytical settings
research_trends/        Cloud ingestion, Spark pipeline, analysis, topic network, contracts, data access
src/ingestion/          Preserved local collector and development-sample generator
src/processing/         Shared processing imports
src/analysis/           Shared analytical imports
src/networks/           Topic-network imports
src/app/main.py         Compatibility entry point for the explorer
notebooks/pipeline.py   Thin parameterized Databricks job notebook
databricks.yml          Job and app deployment bundle
app.py                  Five-tab explorer: Key findings first, then topics, indicators, network, methodology
tests/                  Regression and integration tests
docs/                   Data contract, architecture, reports, product guide, progress
data/sample/            Tracked 5,000-record development fixture
```

Start with the [executive summary](docs/executive_summary.md), [architecture](docs/architecture.md), [analysis report](docs/analysis_report.md), [product guide](docs/product_guide.md), [data-quality report](docs/data_quality.md), [fresh-machine validation](docs/fresh_validation.md), and [verified cloud run](docs/cloud_run.md). [Presentation notes](docs/presentation_notes.md) provide a timed demo outline.

See [`docs/integration.md`](docs/integration.md) for integration decisions and [`CONTRIBUTING.md`](CONTRIBUTING.md) for branch/PR conventions. The teammate's original ingestion report is retained as historical provenance for a different local extract.

## AI disclosure and sources

Copilot SDK in VS Code helped scaffold the initial repository, documentation, data contract, and sample extraction. Additional AI coding assistance supported Databricks integration, checkpoint recovery repairs and tests, indicators and evaluation, and the explorer and documentation. Team members must review generated work, validate conclusions, and understand the methods presented.

Data: [OpenAlex](https://openalex.org/), CC0. References: [API authentication](https://help.openalex.org/api/authentication/), [pagination](https://help.openalex.org/api/paging/), [topics](https://help.openalex.org/data/topics/), [Databricks storage](https://docs.databricks.com/aws/en/files/files-recommendations). Code retains the [MIT License](LICENSE).
