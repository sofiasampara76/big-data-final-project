# Team integration decisions

The integration branch starts from `feature/team-project-foundation` at `fdf8d5f8`. Existing sample provenance, the collector, raw references, authorship/institution fields, MIT license, and branch conventions are retained or extended. The Databricks pipeline, analytical functions, explorer, and tests are added without merging into `main`.

## Population and metadata are separate

The original collector is capped by year and ordered by publication date. It is useful for metadata processing but cannot measure population publication growth. The integrated workflow freezes an independent complete topic-year panel using OpenAlex group counts. Core statistics use primary topics and the complete selected AI/computer-vision denominator. The bounded metadata corpus is identified explicitly in manifests, validation, and the explorer.

The December 7 source panel has 101 topics and 1,111 observations for 2015–2025. Population definitions must match before reuse. The cloud workflow collects 100,000 works because the teammate's generated local Parquet files are not available through Git. The tracked 5,000-record sample is unchanged.

## Checkpoint repair

The old collector advanced its cursor/count before pending records were saved. The repaired collector writes the full pending buffer to temporary Parquet, renames it to a committed batch without overwriting, then advances the checkpoint. On restart it reconciles durable IDs and batch numbers, safely replaying pages after a crash between the write and checkpoint update. Changed/unversioned checkpoints and fresh runs targeting existing batches are rejected.

Regression tests cover interruptions before a flush and after a durable write. API keys are sent as authorization headers rather than URL query parameters.

## Contract changes

`work_topics` gains `is_primary`. Core `topic_year` counts use primary assignments with `counting_method='primary'`; all-assignment counts must not be substituted. Population author/institution counts remain null because only bounded publication metadata is collected. `metadata_topic_year` provides known-author/institution counts for that separate corpus. The long `topic_scores` format is exposed as a view over analytical outputs.

Physical objects use the `research_trends_` prefix in `workspace.default`. CREATE SCHEMA is unavailable to this account, so the workflow uses its existing schema permissions. No unrelated tables are modified.

## Analytical defaults

- Three-year recent and previous windows.
- At least 100 recent publications; sensitivity checks at 50 and 200.
- Cutoffs 2020–2023; two-year outcome horizon; top-ten overlap.
- Equal-weight percentile composite, publication-volume and growth baselines.
- Current citation totals excluded from historical features.
- Retrospective current-taxonomy analysis, without claims to reconstruct historical snapshots or predict scientific importance.
