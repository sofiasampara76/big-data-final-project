# Team progress

This file is the shared project checklist. Update checkboxes and status notes
through pull requests; use `Participant 1–4` until names and task ownership are
confirmed by the team. No GitHub Issues or Projects are used for this tracker.

## Stage 0 — Foundation

- [x] Repository structure, ignore rules, dependencies, license, and branch
  conventions added. *(Participant 1; repository admin still needs to enable
  `main` protection and add collaborators.)*
- [x] Shared data contract documented in `docs/data_contract.md`. *(Participant 1)*
- [x] README scaffold, data sources, and AI disclosure added. *(Participant 1)*
- [x] OpenAlex API access and paging limits checked; extraction decision
  documented in `docs/openalex.md`. *(Participant 1)*
- [x] 5,000-record development sample added under `data/sample/` for team use.
  *(Participant 1)*
- [ ] Confirm team members, final subfield/topic scope, and ownership.

## Stage 1 — Data collection

- [x] Build restartable, logged OpenAlex ingestion with cursor paging and
  Parquet batches. *(Participant 1)*
- [x] Record corpus size, retrieval date, and collection limitations.
  *(Participant 1)*
- [ ] Prototype cleaning on the shared sample. *(Participant 2)*
- [ ] Prototype metrics on the shared sample. *(Participant 3)*
- [ ] Build Streamlit shell with placeholder data. *(Participant 4)*

## Stage 2 — Processing and aggregation

- [ ] Normalize IDs/dates/topics; handle missing values, duplicates, and
  out-of-scope records. *(Participant 2)*
- [ ] Build `works`, `work_topics`, `citations`, and `topic_year` Parquet
  outputs and a data-quality report. *(Participant 2)*
- [ ] Add end-to-end `make all` orchestration and schema tests.
  *(Participant 1)*

## Stage 3 — Analysis

- [ ] Analyze absolute/relative topic growth, field share, and stability.
  *(Participant 2)*
- [ ] Implement growth indicators, rank comparisons, and leakage-safe
  historical backtesting. *(Participant 3)*
- [ ] Evaluate an optional growth-classification model. *(Participant 3)*
- [ ] Create an aggregated topic graph, network metrics, and visualizations.
  *(Participant 4; stretch goal)*

## Stage 4 — Data product

- [ ] Build topic selection, trends, comparisons, and indicator rankings in
  Streamlit using processed data only. *(Participant 4)*
- [ ] Integrate score explanations and related-topic network when ready.
  *(Participants 3–4)*

## Stage 5 — Documentation and presentation

- [ ] Write executive summary, architecture, analysis report, and product
  guide. *(Participants 1–4; by section ownership)*
- [ ] Prepare 15-minute presentation and rehearse end-to-end demo.
  *(All participants)*

## Stage 6 — Final checks

- [ ] Verify a clean setup from README on a fresh machine.
  *(A participant other than the ingestion author)*
- [ ] Remove secrets and temporary files, pin dependencies, and prepare a
  backup demo. *(All participants)*
