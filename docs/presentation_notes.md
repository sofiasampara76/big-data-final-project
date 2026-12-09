# Presentation and demo notes

This is a 15-minute speaking/demo outline, not a slide deck. Assign actual team members before rehearsal. Reserve five further minutes for questions.

| Time | Evidence to show | Point to explain |
|---|---|---|
| 0:00–1:30 | Question and scope | Publication attention in AI/computer vision, not scientific importance. |
| 1:30–3:30 | Architecture and dataset header | Complete population panel versus bounded 100,000-record metadata; shared cloud storage. |
| 3:30–5:00 | Job graph and validation | Seven stages, durable checkpoints, Spark, Delta, publication after checks. |
| 5:00–7:00 | Count/share topic comparisons | Field growth changes the meaning of absolute topic growth. Open topic examples. |
| 7:00–9:00 | Indicator explanation | Three-year windows, eligibility, percentile composite, duplicated growth ordering. |
| 9:00–11:00 | Evaluation view | Cutoffs, future outcomes, baselines, sensitivity, correlation versus top-ten overlap. |
| 11:00–12:00 | Topic network tab | Communities, bridging topics, and whether boundary position adds anything beyond growth. |
| 12:00–13:30 | Analysis report | Mean relative-growth correlation 0.788; 2023 top-ten overlap 0.10; co-assignment ARI 0.872 versus citation ARI 0.572; current taxonomy limitations. |
| 13:30–15:00 | Provenance and contributions | Reproducibility, explicit AI disclosure, optional extensions. |

Before presenting, open the app and successful run, authorize access if prompted, and allow the warehouse to start. Confirm `synevir-release-20261209`, 101 topics, 1,994,697 population publications, and 100,000 metadata records. Keep [analysis_report.md](analysis_report.md), its figures, and [cloud_run.md](cloud_run.md) available as evidence backup. Rehearse without triggering new acquisition.

Live sequence: verify the header; compare three topics in count/share; inspect one topic's examples; select the latest ranking cutoff; show component contributions and agreement; compare evaluation measures and the 2023 result; change the threshold; download the provenance manifest.

Prepare answers about annual caps, identical growth orderings, information available at each cutoff, incomplete reference edges, crash recovery, failed validation, Spark versus small aggregate calculations, and acquiring a new taxonomy snapshot.

Team review, named contributions, slides, rehearsal, and final submission remain team activities. Present the classification model as an optional extension. Show network results only after a cloud run has produced them.
