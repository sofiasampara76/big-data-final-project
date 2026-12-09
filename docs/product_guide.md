# Product guide

## Open the explorer

Open [Research Landscape Explorer](https://research-landscape-synevir-7474643786169745.aws.databricksapps.com) with an account that has access to the team's app. On first use, review Databricks' authorization page. A workspace administrator manages teammate access. Users do not enter an OpenAlex API key in the product.

For release `synevir-release-20261209`, the header shows **101 topics**, **1,994,697 publications represented** and **2015–2025**; the sidebar gives the **100,000 metadata records** of the sample. The sidebar identifies the dataset and source completion time. **Refresh published dataset** loads a newly published release and clears cached reads, including network data and publication examples. A stopped SQL warehouse may take time to start.

All trends use the complete annual panel. Publication examples use the separate bounded metadata corpus. Its capped annual totals do not estimate publication volume. An explicit synthetic local preview displays a warning and must not be presented as OpenAlex findings.

## Key findings

The first tab answers the project question in four steps, each with one chart and a sentence computed from the published tables: (1) the whole field grew about threefold, so a topic is judged by its share, illustrated by a topic whose count rose while its share fell; (2) the fastest share gainers at the latest cutoff, marked by whether they are also among the largest topics; (3) the historical test of each indicator against the volume baseline; (4) whether the fastest growers bridge research communities and whether that adds anything beyond growth. Effects are claimed only when they pass a fixed threshold and have the same sign at every historical cutoff. A closing list states the conclusions and limits. The remaining tabs (**Topic explorer**, **Indicators**, **Topic network**, **Methodology**) let a user check each step.

## Topic explorer

Choose up to five topics, adjust the publication-year range, and switch **Measure** between **Publication count** and **Share of selected field**. A topic's count can rise while its share falls as the surrounding field expands.

Expand a topic to read its description, visit OpenAlex, and inspect up to 25 publication examples. These examples are neither a complete bibliography nor representative. Some topics have few metadata examples despite large population counts. **Download displayed annual data** exports the filtered comparison, including population denominators, as CSV.

## Indicator comparison

Select a **Cutoff year** and **Ranking indicator**. The chart shows the top 15 eligible topics. Early cutoffs can have no eligible topics: the method requires six observed publication years and at least 100 publications in the recent three-year window.

**Explain a topic** shows its relative-growth percentile and component percentiles. Relative growth is the default ranking. An expander retains the legacy composite and, for new releases, the exploratory 50/50 relative-growth–acceleration candidate. Percentiles express position among eligible topics at the cutoff; scores are not probabilities. The ranking-agreement expander displays indicator correlations. Growth and relative growth have identical orderings because the field adjustment is common. Their agreement is not independent evidence.

The **All topics, including eligibility explanations** expander includes unranked topics and their reasons. **Download cutoff indicators** exports the full cutoff table, including topics outside the chart's first 15.

## Topic network

The tab explains why the network matters and then answers four questions, each with a chart and a sentence generated from the data. **Link two topics when…** switches between links from shared classification (OpenAlex assigns both topics to one work) and citations (a work of one topic cites a work of the other, both in the metadata corpus). Links come from the metadata sample, so they are partial and their strengths depend on its size.

1. **Communities.** The map shows topics sized by recent publications and coloured by Louvain community; communities come from a consensus of 30 Louvain runs, are named after their hub (the member with the most links inside the community) with the number of other members (+N), and single-topic communities are shown as not linked. Each hub is labelled on the map. A stability sentence reports how well the grouping survives dropping half of the linking papers (ARI); border topics that often switch community are drawn as rings, and a warning replaces the interpretation when the split is not reproducible. **How are the communities found and named?** explains the method in plain language. **Strongest links shown** thins the drawing; **Which topics are in each community?** lists members.
2. **Shift of attention.** Bars show the change in each community's share of all papers between the first and last three years (percentage points, from the complete panel), next to a 100% area chart of the field's composition. The text lists every community that gained or lost at least one percentage point.
3. **Bridges.** The five topics with the highest participation coefficient and how their links split across communities. **Explore the neighbours of any topic** lists a topic's strongest partners, its community, bridging score, share of links outside the field, and number of linked topics.
4. **Do bridges grow faster?** **Network measure to test** picks bridging, links outside the field, or betweenness. At each historical cutoff the network is rebuilt from works published up to that year and topics are split into thirds by growth and by the chosen measure; grouped bars show each third's later change in share. A useful signal makes a staircase, as growth does. **Historical check, all numbers** lists the Spearman and partial correlations quoted in the text. **Download network metrics** exports the node table.
## Evaluation and methodology

Choose minimum recent count 50, 100, or 200 and either **Spearman correlation** or **Top-ten overlap**. Each point is a historical cutoff. Features use years through the cutoff; outcomes compare pooled publication share in the following two years with the final two observed years. Volume and growth alone provide baselines.

Spearman correlation describes agreement across the eligible ranking. Top-ten overlap measures agreement among the highest-growth topics; fewer than ten eligible topics reduces the available k. A favorable overall correlation can coexist with poor top-ten agreement. Overlapping outcome windows are not independent experiments.

Read definitions and limitations beneath the table. Quality/provenance reports validation checks, missing-data statistics, reconciliation notes, and the fingerprint. **Download provenance manifest** exports these details as JSON. [The analysis report](analysis_report.md) contains measured findings and figures.

## Demonstration and troubleshooting

A short demo verifies the dataset header, compares topics in count/share views, opens publication examples, changes ranking cutoffs, explains the composite, compares evaluation measures, and downloads provenance. [Presentation notes](presentation_notes.md) give a timed outline.

If the app is waiting for a dataset or warehouse, allow the warehouse to start and refresh. An operator should inspect app logs, the warehouse resource, and service-principal table permissions. This state never displays replacement data. A new release appears only after successful validation/publication; failed runs leave the current release available. Follow [README deployment commands](../README.md).

For a temporary connection failure, use the committed [analysis report](analysis_report.md), figures, and [successful run](cloud_run.md) as evidence. Synthetic preview is useful for development, but is not a backup of the findings. A classification model is not implemented. Releases published before the network stage show a notice in the network tab until the pipeline is run again.

## Team development and deployment

The explorer is Git-backed: repository `sofiasampara76/big-data-final-project`, branch `main` for reviewed integration changes. Create a feature branch from `main`, push changes, and open a PR. To update the live app after review, merge the PR, then commit/push the selected code and use **Deploy → From Git** on the app Overview page, or the README's `apps deploy --git-branch main` command. The deployment records the exact resolved commit. Deployment is manual for this public repository. The app URL, permissions, warehouse and published dataset remain associated with the existing app; ingestion/analysis changes require a separate pipeline run and new dataset ID.
