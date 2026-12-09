from __future__ import annotations

import json
import os

import pandas as pd
import plotly.express as px
import streamlit as st

from research_trends.data_access import WarehouseReader

st.set_page_config(page_title="Research Landscape", page_icon="◈", layout="wide")
st.markdown("""<style>
.stApp{background:#f5f7fa} [data-testid="stSidebar"]{background:#eaf0f3}
.block-container{max-width:1440px;padding-top:2.1rem} h1,h2,h3{letter-spacing:-.035em;color:#173b46}
[data-testid="stMetric"]{background:white;border:1px solid #dce5e9;border-radius:12px;padding:18px}
.eyebrow{color:#167b78;font-size:.76rem;letter-spacing:.15em;font-weight:700}
.lead{color:#617481;font-size:1.05rem;max-width:850px;margin-bottom:1.5rem}
[data-testid="stTabs"] button{font-weight:600} footer{display:none}
</style>""", unsafe_allow_html=True)

PALETTE = ["#167b78", "#d49539", "#526bb2", "#b46578", "#6b8e50"]
LABELS = {"growth": "Publication growth", "relative_growth": "Relative growth", "acceleration": "Acceleration",
          "composite": "Composite score", "volume": "Current publication volume"}
DEMO = os.environ.get("RESEARCH_DEMO", "0") == "1"


@st.cache_resource
def reader():
    return WarehouseReader(os.environ.get("DATABRICKS_WAREHOUSE_ID", ""),
                           os.environ.get("RESEARCH_CATALOG", "workspace"),
                           os.environ.get("RESEARCH_SCHEMA", "default"))


@st.cache_data(ttl=60)
def release():
    return reader().release()


@st.cache_data(ttl=3600)
def read_table(name, dataset, fingerprint):
    return reader().read(name, dataset)


@st.cache_data(ttl=3600)
def publication_examples(topic, dataset, fingerprint):
    return reader().examples(topic, dataset)


def chart(figure):
    figure.update_layout(template="plotly_white", font={"family": "Arial", "color": "#344c59"},
                         paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                         margin={"l": 8, "r": 12, "t": 30, "b": 20}, legend_title_text="")
    st.plotly_chart(figure, width="stretch")


st.markdown('<div class="eyebrow">SCIENTIFIC RESEARCH · 2015–2025</div>', unsafe_allow_html=True)
st.title("Research Landscape Explorer")
st.markdown('<div class="lead">Follow research activity, compare signals of growing attention, and examine what those signals capture.</div>',
            unsafe_allow_html=True)
try:
    if DEMO:
        from research_trends.demo import demo_data

        frames, manifest = demo_data()
        st.warning("Synthetic preview — these curves and evaluation results are test examples, not OpenAlex findings.")
    else:
        manifest = release()
        frames = {name: read_table(name, manifest["dataset_id"], manifest["fingerprint"]) for name in
                  ("gold_topic_year", "gold_indicators", "gold_evaluation", "dim_topics", "gold_reconciliation")}
except Exception as exc:
    st.info("The explorer is waiting for a published dataset or an available SQL warehouse.")
    st.write(str(exc))
    st.caption("Deployment: set the SQL warehouse resource, grant the app access to Gold tables, and run the pipeline. "
               "For an explicitly synthetic local preview, set RESEARCH_DEMO=1.")
    st.stop()

panel, signals, evaluation, topics = (frames[n] for n in
                                    ("gold_topic_year", "gold_indicators", "gold_evaluation", "dim_topics"))
panel = panel.copy()
panel["share_pct"] = panel.n / panel.field_n * 100
topic_names = dict(zip(topics.topic_id, topics.topic_name, strict=True))
with st.sidebar:
    st.markdown("### Dataset")
    st.caption(manifest["dataset_id"])
    st.write("AI & computer vision")
    st.caption(f"Source extraction: {manifest.get('source_completed_at', 'Unavailable')}")
    st.caption("One primary topic per publication. Counts cover the frozen selected field.")
    if st.button("Refresh published dataset", width="stretch"):
        release.clear()
        read_table.clear()
        st.rerun()
    st.divider()
    st.caption("Retrospective analysis under current topic classifications. Scores describe attention and growth, not scientific importance.")

a, b, c, d = st.columns(4)
a.metric("Topics in the panel", f"{panel.topic_id.nunique():,}")
b.metric("Publications represented", f"{int(panel.n.sum()):,}")
c.metric("Publication years", f"{int(panel.year.min())}–{int(panel.year.max())}")
d.metric("Metadata records", f"{manifest.get('metadata_records', 0):,}")
if manifest.get("collection_mode") == "bounded":
    st.caption("Trend statistics use the complete annual panel. Publication examples use a separate, bounded metadata extract; "
               "its capped yearly totals are not used to estimate growth.")
landscape, rankings, evidence = st.tabs(["Topic explorer", "Indicator comparison", "Evaluation & methodology"])

with landscape:
    st.subheader("How research attention changes")
    initial = topics[topics.is_case_study].topic_id.head(3).tolist() or topics.topic_id.head(3).tolist()
    chosen = st.multiselect("Compare up to five topics", options=topics.topic_id.tolist(), default=initial,
                            format_func=lambda t: topic_names[t], max_selections=5)
    years = st.slider("Publication year range", int(panel.year.min()), int(panel.year.max()),
                      (int(panel.year.min()), int(panel.year.max())))
    metric = st.radio("Measure", ["Publication count", "Share of selected field"], horizontal=True)
    view = panel[panel.topic_id.isin(chosen) & panel.year.between(*years)]
    if view.empty:
        st.info("Select at least one topic to compare its development.")
    else:
        value = "n" if metric == "Publication count" else "share_pct"
        chart(px.line(view, x="year", y=value, color="topic_name", markers=True,
                      color_discrete_sequence=PALETTE,
                      labels={"year": "Publication year", value: metric + (" (%)" if value == "share_pct" else "")}))
        descriptions = topics[topics.topic_id.isin(chosen)]
        for topic in descriptions.itertuples():
            with st.expander(topic.topic_name):
                st.write(topic.description)
                st.caption(f"{topic.topic_id} · {topic.subfield_name}" + (" · Detailed case study" if topic.is_case_study else ""))
                st.link_button("View topic in OpenAlex", f"https://openalex.org/{topic.topic_id}")
                if not DEMO:
                    papers = publication_examples(topic.topic_id, manifest["dataset_id"], manifest["fingerprint"])
                    if not papers.empty:
                        papers = papers.copy()
                        papers["OpenAlex"] = "https://openalex.org/" + papers.work_id
                        st.dataframe(papers[["title", "year", "OpenAlex"]], hide_index=True, width="stretch",
                                     column_config={"OpenAlex": st.column_config.LinkColumn(display_text="Open publication")})
                        st.caption("Examples from the bounded metadata corpus; not a representative or complete topic bibliography.")
        st.download_button("Download displayed annual data", view.to_csv(index=False), "topic_comparison.csv", "text/csv")

with rankings:
    st.subheader("Compare indicators of growing attention")
    left_control, right_control = st.columns([1, 2])
    cutoff = left_control.selectbox("Cutoff year", sorted(signals.cutoff.unique(), reverse=True))
    method = right_control.selectbox("Ranking indicator", list(LABELS), format_func=LABELS.get)
    selected = signals[signals.cutoff == cutoff].copy()
    eligible = selected[selected.eligible].sort_values([method, "topic_id"], ascending=[False, True])
    st.caption(f"{len(eligible)} eligible topics · Six years of history · At least 100 publications in the recent three-year window")
    if eligible.empty:
        st.info("No topics meet the history and volume requirements at this cutoff. Their availability is shown below.")
    else:
        chart(px.bar(eligible.head(15).iloc[::-1], x=method, y="topic_name", orientation="h",
                     color_discrete_sequence=PALETTE, labels={method: LABELS[method], "topic_name": "Topic"}, height=500))
        details = st.selectbox("Explain a topic", selected.topic_id.tolist(), format_func=lambda t: topic_names[t])
        row = selected[selected.topic_id == details].iloc[0]
        if not row.eligible:
            st.info(row.reason)
        else:
            components = pd.DataFrame({"Indicator": [LABELS[x] for x in ("growth", "relative_growth", "acceleration")],
                                       "Percentile": [row[f"{x}_percentile"] for x in ("growth", "relative_growth", "acceleration")]})
            components["Contribution to score"] = components.Percentile / 3
            st.metric("Composite score", f"{row.composite:.1f} / 100")
            st.dataframe(components, hide_index=True, width="stretch")
            st.caption("Each component has equal weight. Correlated components agreeing is not independent confirmation.")
        correlations = eligible[["growth", "relative_growth", "acceleration", "composite"]].corr(method="spearman")
        with st.expander("How much do the rankings agree?"):
            chart(px.imshow(correlations.rename(index=LABELS, columns=LABELS), zmin=-1, zmax=1,
                            color_continuous_scale="BrBG", text_auto=".2f", aspect="auto"))
    with st.expander("All topics, including eligibility explanations"):
        st.dataframe(selected[["topic_name", "eligible", "reason", "recent_count", "growth", "relative_growth", "acceleration", "composite"]],
                     hide_index=True, width="stretch")
    st.download_button("Download cutoff indicators", selected.to_csv(index=False), f"indicators_{cutoff}.csv", "text/csv")

with evidence:
    st.subheader("What the historical comparison shows")
    threshold = st.select_slider("Minimum recent publication count", options=sorted(evaluation.threshold.unique()), value=100)
    ev = evaluation[evaluation.threshold == threshold].copy()
    ev["Indicator"] = ev.method.map(LABELS)
    metric = st.radio("Evaluation measure", ["Spearman correlation", "Top-ten overlap"], horizontal=True)
    column = "spearman" if metric == "Spearman correlation" else "top_k_overlap"
    evaluation_chart = px.line(ev, x="cutoff", y=column, color="Indicator", markers=True,
                               color_discrete_sequence=PALETTE,
                               labels={"cutoff": "Historical cutoff year", column: metric})
    evaluation_chart.update_xaxes(dtick=1, tickformat="d")
    evaluation_chart.update_yaxes(range=[-1, 1] if column == "spearman" else [0, 1])
    chart(evaluation_chart)
    st.caption("The final cutoff is held out from methodological changes. Overlapping outcome windows are not independent tests. "
               "When fewer than ten topics qualify, overlap uses the available number k.")
    st.dataframe(ev.drop(columns=["dataset_id"], errors="ignore"), hide_index=True, width="stretch")
    st.markdown("""**Definitions**

- Publication growth compares the latest three-year total with the preceding three-year total, using a log ratio and one-publication smoothing.
- Relative growth subtracts the growth of the complete selected field.
- Acceleration compares the slopes of annual log counts in those two windows.
- The composite averages the three percentile ranks among eligible topics.
- Historical outcomes compare publication share in the next two years with the final two observed years.

**Interpretation limits**

The taxonomy and records reflect the frozen extraction date, so these are retrospective experiments rather than a reconstruction of historical database snapshots. "Emerging" means growing attention within this scope. Current citation totals do not enter historical scores. Preprints, current retraction exclusions, coverage changes, and metadata corrections can affect trends.
""")
    st.markdown("#### Dataset quality and provenance")
    validation = manifest.get("validation", {})
    checks = validation.get("checks", {})
    st.dataframe(pd.DataFrame([{"Check": name.replace("_", " ").capitalize(), "Passed": bool(passed)}
                               for name, passed in checks.items()]), hide_index=True, width="stretch")
    if validation.get("drift_note"):
        st.write("Count reconciliation note:", validation["drift_note"])
    if validation.get("quality"):
        st.json(validation["quality"], expanded=False)
    st.caption(f"Analytical fingerprint: {manifest['fingerprint']}")
    st.download_button("Download provenance manifest", json.dumps(manifest, indent=2), "dataset_manifest.json", "application/json")
    st.caption("Data: OpenAlex, CC0. Prototype for an academic research project.")
