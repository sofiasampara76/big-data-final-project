# System architecture

## Boundaries and data flow

Databricks provides shared execution and storage. Git contains code, configuration, tests, documentation, and the original development fixture. Production batches, checkpoints, manifests, and Delta tables stay in the workspace. Developers need a code checkout and authenticated tools; permanent local data copies are optional.

```mermaid
flowchart LR
    OA[OpenAlex API] --> P[Complete topic-year panel]
    OA --> W[Bounded work metadata]
    P --> V[Unity Catalog Volume: batches and manifests]
    W --> V
    V --> S[Spark normalization]
    S --> D[Delta Silver works]
    V --> A[Indicators and historical evaluation]
    A --> G[Delta Gold results]
    D --> Q[Validation and reconciliation]
    G --> Q
    Q --> R[Published release manifest]
    R --> U[Streamlit explorer]
    G --> U
    D --> U
```

The canonical population definition is `config/config.yaml`: years 2015–2025, primary-topic subfields 1702 and 1707, four publication types, and current retraction exclusion. Each qualifying publication contributes to one primary topic. Frozen membership defines a complete topic-by-year grid, including genuine zeros. Eight case-study topics provide illustrations; analysis includes all 101 frozen topics.

The complete panel uses OpenAlex aggregate counts and supplies all growth denominators, rankings, and outcomes. The bounded metadata path collects 100,000 records under annual caps, sampled randomly within each year using seed 42. Sampling fractions are recorded; this is not a uniform whole-period sample. It supplies examples and known entities. Its completion marker means the configured extraction completed; it does not mean the publication population was exhausted. Manifests separately expose `collection_mode`, `population_complete`, and the selection rule.

## Acquisition and recovery

`research_trends/openalex.py` handles authentication, retryable failures, rate limits, and a request budget. The API key uses an authorization header. Notebooks retrieve it from the `research-trends/openalex-api-key` secret. The explorer does not receive this secret.

Metadata pages accumulate into compressed JSONL batches in `/Volumes/workspace/default/research_trends_raw/<dataset_id>`. Batches are immutable and checksummed. The checkpoint advances after the corresponding data is saved. Restart verifies scope and committed data before continuing. Interrupted writes, changed scope, explicit smoke samples, and incomplete annual responses cannot silently become publishable releases.

The aggregate panel freezes taxonomy, filters, count rows, and completion time. New runs acquire a fresh panel by default. Explicit panel reuse checks years, subfields, publication types, and retraction rules, then records lineage under the new dataset. A different population definition requires new acquisition. Failed aggregate requests never become zeros.

The preserved local collector in `src/ingestion` provides an optional Parquet fallback. Its repaired protocol saves the entire pending buffer before recording cursor/count progress. After interruption between a durable batch and its checkpoint, restart recovers durable IDs and replays the older cursor safely. The original tracked fixture remains development data, not analytical evidence.

## Processing and contracts

`notebooks/pipeline.py` is the parameterized entry point. The on-demand job executes bootstrap, ingest_panel, ingest_works, normalize, analyze, validate, and publish. It permits one active run and bounded acquisition retries. `databricks.yml` records the job, app, serverless environment, and workspace resources.

Spark SQL expressions normalize work IDs, years, titles, DOIs, topic assignments, authorships, institutions, and references. Deterministic deduplication favors the latest source update. Missing optional fields create quality flags. Rejections and duplicates are measured. Primary-topic inference from the first topic is flagged when needed for older fixtures. Normalization needs no Python UDF or RDD transformation.

Silver holds bounded metadata. Gold holds the complete panel, topic dimension, indicators, evaluation, reconciliation, and bounded entity aggregates. Small panel calculations use deterministic pandas/SciPy functions after Spark processes metadata. Each dataset is isolated by `dataset_id`; writes replace only its unpublished partition. Published dataset IDs are immutable.

Tables and views use the `research_trends_` prefix in existing writable `workspace.default`. This avoids unrelated objects and catalog-level schema creation. Compatibility views expose the team's `works`, `work_topics`, `citations`, `topic_year`, `topic_scores`, and `metadata_topic_year` interfaces. [The data contract](data_contract.md) defines physical names and counting rules. Complete-population author/institution counts are unknown and remain NULL; bounded known counts have a separate interface.

Indicators compare recent and previous three-year windows, require six observed years and 100 recent publications, and break ties by topic ID. Relative growth is primary; the original composite is legacy and the 50/50 candidate is exploratory. Primary retrospective comparisons use cutoffs 2020–2023 and a two-year horizon. Horizons 1/2/3 are compared separately on common feasible cutoffs. Current citations do not enter count-based features. See [the versioned protocol](evaluation_protocol.md). The regenerated numerical report uses the published release identified in its provenance.

## Topic network

During `analyze`, Spark aggregates annual topic pairs from Silver: co-assigned topics on each work and citations between works whose primary topics differ, with both works in the corpus. Only this small pair table reaches the driver. `research_trends/network.py` builds NetworkX graphs, consensus Louvain communities (30 seeds), participation, betweenness, and external share, checks community stability by dropping half of the linking works 20 times, then evaluates the measures at each cutoff using works up to that year. The pandas `pair_counts` and Spark `topic_pairs_frame` are tested for equal output. Results land in `gold_topic_pairs`, `gold_network_nodes`, `gold_network_evaluation`, and `gold_network_history` (per-topic rows behind the evaluation) and enter the analytical fingerprint. `research_trends/story.py` turns the Gold tables into the explorer's generated sentences using fixed, documented thresholds.

## Publication and application access

Validation requires completed configured acquisition, valid unique work IDs, a complete panel, and reconciled counts. For bounded metadata, coverage must not exceed full-population counts; equality is not required. A source-drift override requires a recorded note. Smoke runs cannot publish.

Publication verifies prerequisites, prepares compatibility views and app permissions, then appends a release manifest. That manifest includes identity, source completion, quality checks, configuration/code provenance, and an analytical fingerprint of sorted result values. The explorer reads the latest release and pins subsequent queries/caches to its dataset and fingerprint. Published table contracts record row counts, columns and numeric-canonical fingerprints, verified before publication and on cached analytical reads. An incomplete newer dataset cannot mix with the displayed release.

The app uses its Databricks service principal and existing SQL warehouse, with SELECT on required project tables/views and CAN_USE on the warehouse. The four graph tables can remain owned by a teammate: publication creates owner-rights `research_trends_app_gold_*` views and grants SELECT on those views. Their join to the release registry exposes published dataset IDs, including older IDs pinned by existing app sessions. This avoids needing MANAGE on teammate-owned tables. SQL identifiers are validated, values are parameterized, and publication examples are limited to 25 per topic. Statistics use Gold; examples use Silver. Databricks controls user access. First-use browser authorization is separate from OpenAlex-key storage.

The app pulls code directly from the GitHub repository, currently branch `feature/scoring-graph-fixes`. Each deployment records its resolved commit; app changes must be committed and pushed before deployment. Databricks Apps manages the app and its warehouse resource; `apps deploy --git-branch` or the UI supplies the Git reference at deployment time. The app was unbound from bundle management without recreation because the current bundle/API path rejects updating a manual Git reference. The bundle still manages the notebook job and passes the existing app's client ID through its `app_principal` variable. `app.yaml` defines execution/environment settings for Git deployments. Python 3.12 uses the committed `pyproject.toml`, `uv.lock` and `.python-version`; the optional pip export is named `requirements-local.txt` so Apps selects uv. The public repository uses manual Git deployments. Notebook job files still synchronize into the workspace through the bundle. Synthetic preview requires explicit `RESEARCH_DEMO=1` and displays a warning. Failed production reads never substitute synthetic data.

## Verification and operational limits

Tests cover crash recovery, scope mismatch, quota/retry handling, panel integrity, temporal isolation, determinism, contracts, and application states. Separate Spark SQL tests check normalization; the successful seven-stage cloud run verifies the platform path. [The cloud report](cloud_run.md) links the evidence. Locked dependencies repeat the code checks. A GitHub Actions template is included; enabling it requires a maintainer with workflow permissions.

Exact source reproduction requires retaining frozen cloud batches and manifests because OpenAlex changes over time. Current taxonomy, coverage, retractions, and historical corrections constrain interpretation. New snapshots use new dataset IDs and can be reviewed before publication. App/docs changes deploy without rerunning or overwriting published data. Topic networks are implemented; a separate predictive classification model remains an optional extension.
