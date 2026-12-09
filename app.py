from __future__ import annotations

import json
import os

import networkx as nx
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from research_trends import story
from research_trends.analysis import primary_evaluation
from research_trends.data_access import WarehouseReader, optional_tables

st.set_page_config(page_title="Research Landscape", page_icon="◈", layout="wide")
st.markdown("""<style>
.stApp{background:#f5f7fa} [data-testid="stSidebar"]{background:#eaf0f3}
.block-container{max-width:1440px;padding-top:4.5rem} h1,h2,h3{letter-spacing:-.035em;color:#173b46}
[data-testid="stMetric"]{background:white;border:1px solid #dce5e9;border-radius:12px;padding:18px}
.eyebrow{color:#167b78;font-size:.76rem;letter-spacing:.15em;font-weight:700}
.lead{color:#617481;font-size:1.05rem;max-width:850px;margin-bottom:1.5rem}
.howto{background:#eaf4f3;border-left:3px solid #167b78;border-radius:6px;padding:10px 14px;color:#344c59;
       font-size:.93rem;margin:.2rem 0 1rem 0}
[data-testid="stTabs"] button{font-weight:600} footer{display:none}
</style>""", unsafe_allow_html=True)

PALETTE = ["#167b78", "#d49539", "#526bb2", "#b46578", "#6b8e50"]
LABELS = {"growth": "Publication growth", "relative_growth": "Relative growth", "acceleration": "Acceleration",
          "composite": "Legacy composite (duplicated growth)",
          "composite_candidate": "Exploratory 50/50 composite", "volume": "Current publication volume"}
# Indicators are stored in log units; the explorer shows them in units people read directly.
READABLE = {
    "growth": (np.exp, "Papers vs the previous 3 years (×)", "{:.2f}×"),
    "relative_growth": (np.exp, "Topic / field growth factor (×)", "{:.2f}×"),
    "acceleration": (lambda x: 100 * x, "Change in yearly growth rate (≈ percentage points)", "{:+.0f} pts"),
    "composite": (lambda x: x, "Composite score (0–100)", "{:.0f}"),
    "composite_candidate": (lambda x: x, "Exploratory score (0–100)", "{:.0f}"),
    "volume": (lambda x: x, "Papers in the cutoff year", "{:,.0f}"),
}


def readable(frame, column):
    convert, _, template = READABLE[column]
    return convert(frame[column]).map(lambda v: "—" if pd.isna(v) else template.format(v))


DEMO = os.environ.get("RESEARCH_DEMO", "0") == "1"
LOCAL_DIR = os.environ.get("RESEARCH_LOCAL_DIR", "")
NETWORK_TABLES = ("gold_topic_pairs", "gold_network_nodes", "gold_network_evaluation")
LAYER_LABELS = {"co_assignment": "Shared classification", "citation": "Citations between topics"}
METRIC_LABELS = {"participation": "Community bridging (participation)", "external_share": "Links outside the field",
                 "betweenness": "Betweenness centrality"}
COMMUNITY_COLORS = PALETTE + ["#8a6fb0", "#c2703d", "#3f8fb5", "#9a9a3a", "#5f5f6e", "#c25a5a"]


@st.cache_resource
def reader():
    if LOCAL_DIR:
        from research_trends.local import LocalReader

        return LocalReader(LOCAL_DIR)
    return WarehouseReader(os.environ.get("DATABRICKS_WAREHOUSE_ID", ""),
                           os.environ.get("RESEARCH_CATALOG", "workspace"),
                           os.environ.get("RESEARCH_SCHEMA", "default"))


@st.cache_data(ttl=60)
def release():
    return reader().release()


@st.cache_data(ttl=3600)
def read_table(name, dataset, fingerprint, expected=None):
    return reader().read(name, dataset, expected) if expected else reader().read(name, dataset)


@st.cache_data(ttl=3600)
def publication_examples(topic, dataset, fingerprint):
    return reader().examples(topic, dataset)


@st.cache_data(ttl=3600)
def network_frames(dataset, fingerprint, expected=None):
    """Network tables arrived after the first release; older releases simply lack them."""
    return optional_tables(reader(), NETWORK_TABLES, dataset, expected)


@st.cache_data(ttl=3600)
def network_history(dataset, fingerprint, expected=None):
    """Per-topic rows behind the historical network test; absent from releases built before it existed."""
    frames = optional_tables(reader(), ("gold_network_history",), dataset, expected)
    return frames["gold_network_history"] if frames else None


@st.cache_data
def layout(edge_records, communities, dataset, layer):
    """Layout of the drawn links only. Links inside a community pull harder than links between communities, so
    communities appear as visible groups; log weights keep a few heavy links from collapsing the picture."""
    group = dict(communities)
    graph = nx.Graph()
    top = max(w for _, _, w in edge_records)
    graph.add_weighted_edges_from(
        (a, b, np.log1p(w) / np.log1p(top) * (1.0 if group.get(a) == group.get(b) else 0.15))
        for a, b, w in edge_records)
    if len(graph) < 2:
        return {n: (0, 0) for n in graph}
    start = nx.kamada_kawai_layout(graph, weight=None)
    return nx.spring_layout(graph, pos=start, weight="weight", seed=0, iterations=300, k=1.2 / np.sqrt(len(graph)))


def howto(text):
    st.markdown(f'<div class="howto">{text}</div>', unsafe_allow_html=True)


def chart(figure):
    figure.update_layout(template="plotly_white", font={"family": "Arial", "color": "#344c59"},
                         paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                         margin={"l": 8, "r": 12, "t": 30, "b": 20}, legend_title_text="")
    st.plotly_chart(figure, width="stretch")


eyebrow = st.empty()  # filled once the dataset is loaded, so years and field come from the data
st.title("Research Landscape Explorer")
lead = st.empty()
try:
    if DEMO:
        from research_trends.demo import demo_data

        frames, manifest = demo_data()
        st.warning("Synthetic preview — these curves and evaluation results are test examples, not OpenAlex findings.")
    elif LOCAL_DIR:
        manifest = release()
        frames = {name: read_table(name, manifest["dataset_id"], manifest["fingerprint"], manifest.get("tables", {}).get(name)) for name in
                  ("gold_topic_year", "gold_indicators", "gold_evaluation", "dim_topics", "gold_reconciliation")}
        st.info("Local OpenAlex build: real topic counts for the whole field, and a random sample of "
                f"{manifest.get('metadata_records', 0):,} works for examples and the topic network.")
    else:
        manifest = release()
        frames = {name: read_table(name, manifest["dataset_id"], manifest["fingerprint"], manifest.get("tables", {}).get(name)) for name in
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
FIELD = " & ".join(sorted(topics.subfield_name.dropna().unique())) if "subfield_name" in topics else "the selected field"
FIELD_RATIO = story.field_totals(panel).iloc[-1] / story.field_totals(panel).iloc[0]
SAMPLE = ("a seeded sample within each year" if manifest.get("metadata_selection") == "random" else
          "a random sample" if manifest.get("collection_mode") == "local_random_sample" else "the bounded metadata corpus")
eyebrow.markdown(f'<div class="eyebrow">SCIENTIFIC RESEARCH · {int(panel.year.min())}–{int(panel.year.max())}</div>',
                 unsafe_allow_html=True)
lead.markdown(f'<div class="lead">Which research topics in {FIELD} are really gaining attention, could we have seen it '
              'coming, and does a topic\'s place among neighbouring topics tell us anything extra?</div>',
              unsafe_allow_html=True)
with st.sidebar:
    st.markdown("### Dataset")
    st.caption(manifest["dataset_id"])
    st.write(FIELD)
    st.caption(f"Source extraction: {manifest.get('source_completed_at', 'Unavailable')}")
    st.caption("One primary topic per publication. Counts cover the frozen selected field.")
    st.caption(f"Sample of {manifest.get('metadata_records', 0):,} works with full metadata, used for paper examples "
               "and the topic network. Trend statistics always use the complete yearly counts.")
    if st.button("Refresh published dataset", width="stretch"):
        release.clear()
        read_table.clear()
        publication_examples.clear()
        network_frames.clear()
        network_history.clear()
        layout.clear()
        st.rerun()
    st.divider()
    st.caption("Retrospective analysis under current topic classifications. Scores describe attention and growth, not scientific importance.")

a, b, c = st.columns(3)
a.metric("Topics in the panel", f"{panel.topic_id.nunique():,}")
b.metric("Publications represented", f"{int(panel.n.sum()):,}")
c.metric("Publication years", f"{int(panel.year.min())}–{int(panel.year.max())}")
network_error = None
try:
    network = ({name: frames[name] for name in NETWORK_TABLES} if DEMO else
               network_frames(manifest["dataset_id"], manifest["fingerprint"], manifest.get("tables")))
except Exception:
    network, network_error = None, "Network data could not be loaded. Check warehouse permissions/availability and refresh."
    st.error(network_error)
if network is not None and network["gold_network_nodes"].empty:
    network = None
howto("<b>Start with Key findings</b>: four steps that answer the question above, each with the chart behind it. "
      "The other tabs let you check any step yourself: <b>Topic explorer</b> (curves for any topic), <b>Indicators</b> "
      "(rankings and why a topic scores high), <b>Topic network</b> (which topics are studied together) and "
      "<b>Methodology</b> (the full historical test and data checks).")
findings, landscape, rankings, network_tab, evidence = st.tabs(
    ["Key findings", "Topic explorer", "Indicators", "Topic network", "Methodology"])

with findings:
    howto("The explanations below are generated from the published tables. Wording follows fixed descriptive "
          "thresholds; these are not significance or equivalence tests. Comparisons remain retrospective.")
    step = story.field_step(panel)
    field, paradox = step["field"], step["paradox"]
    conclusions = [step["conclusion"]]
    st.subheader("1 · " + step["title"])
    left, right = st.columns(2)
    with left:
        totals = px.bar(field.reset_index(), x="year", y="field_n", color_discrete_sequence=[PALETTE[0]],
                        labels={"year": "Publication year", "field_n": "All publications in the field"}, height=300)
        totals.update_xaxes(dtick=1)
        chart(totals)
    with right:
        if paradox is not None:
            example = panel[panel.topic_id == paradox.topic_id]
            fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.12,
                                subplot_titles=(f"{paradox.topic_name}: papers per year", "…its share of the field (%)"))
            fig.add_trace(go.Bar(x=example.year, y=example.n, marker_color="#9fb3bb", showlegend=False,
                                 hovertemplate="%{x}: %{y:,} papers<extra></extra>"), row=1, col=1)
            fig.add_trace(go.Scatter(x=example.year, y=example.share_pct, mode="lines+markers", showlegend=False,
                                     line={"color": PALETTE[1], "width": 3},
                                     hovertemplate="%{x}: %{y:.1f}% of the field<extra></extra>"), row=2, col=1)
            fig.update_yaxes(rangemode="tozero")
            fig.update_annotations(font_size=13, x=0, xanchor="left")
            fig.update_layout(height=300)
            chart(fig)
    st.markdown(step["body"])

    top = story.gainers(signals)
    latest_cutoff = int(signals.cutoff.max())
    step = story.gainers_step(top)
    st.subheader("2 · " + step["title"])
    top["Size"] = np.where(top.among_largest, "Also among the largest topics", "Smaller topic")
    top["vs_field"] = np.exp(top.relative_growth)
    bars = px.bar(top.iloc[::-1], x="vs_field", y="topic_name", orientation="h", color="Size",
                  color_discrete_map={"Also among the largest topics": PALETTE[2], "Smaller topic": PALETTE[0]},
                  hover_data={"recent_count": ":,", "vs_field": ":.2f"}, height=340, text="vs_field",
                  labels={"vs_field": f"Topic / field growth factor, {latest_cutoff - 2}–{latest_cutoff}",
                          "topic_name": "", "recent_count": "Recent publications"})
    bars.update_traces(texttemplate="%{x:.1f}×", textposition="outside", cliponaxis=False)
    bars.add_vline(x=1, line_dash="dot", line_color="#7d8c93", annotation_text="same pace as the field",
                   annotation_position="top")
    bars.update_xaxes(range=[0, top.vs_field.max() * 1.15])
    bars.update_yaxes(categoryorder="total ascending")
    bars.update_layout(legend={"orientation": "h", "y": -0.25})
    chart(bars)
    st.markdown(step["body"] + " *Explore any topic in **Topic explorer**, or see the score breakdown in **Indicators**.*")

    scores = story.backtest(evaluation)
    step = story.backtest_step(scores, LABELS)
    conclusions.append(step["conclusion"])
    st.subheader("3 · " + step["title"])
    shown_scores = scores[scores.method != "growth"].sort_values("spearman")
    shown_scores["Indicator"] = shown_scores.method.map(LABELS).replace(
        {"Current publication volume": "Baseline: pick the biggest topics"})
    test = go.Figure(go.Scatter(
        x=shown_scores.spearman, y=shown_scores.Indicator, mode="markers",
        marker={"size": 13, "color": [("#8d9ba1" if m == "volume" else PALETTE[0]) for m in shown_scores.method]},
        error_x={"type": "data", "symmetric": False, "color": "#b7c6cc", "thickness": 3, "width": 0,
                 "array": shown_scores.spearman_max - shown_scores.spearman,
                 "arrayminus": shown_scores.spearman - shown_scores.spearman_min},
        customdata=shown_scores[["spearman_min", "spearman_max"]].to_numpy(),
        hovertemplate="<b>%{y}</b><br>mean ρ %{x:.2f} (range %{customdata[0]:.2f} to %{customdata[1]:.2f})<extra></extra>"))
    test.add_vline(x=0, line_color="#7d8c93", line_dash="dot", annotation_text="no relation", annotation_position="top")
    test.update_xaxes(range=[min(-0.4, shown_scores.spearman_min.min() - 0.1), 1],
                      title="Spearman ρ with later share gain (dot = mean, bar = range)")
    test.update_layout(height=260)
    chart(test)
    st.markdown(step["body"] + "*Full results by year are in **Methodology**.*")

    position = story.network_position(network["gold_network_nodes"], signals, network["gold_network_evaluation"])         if network else None
    if position is None:
        st.subheader("4 · Research communities")
        st.info(network_error or "This dataset has no topic network yet, so this step cannot be shown.")
    else:
        step = story.network_step(position)
        conclusions.append(step["conclusion"])
        st.subheader("4 · " + step["title"])
        bridges = px.strip(position["nodes"], x="participation", y="group", color="group", hover_name="topic_name",
                           color_discrete_sequence=[PALETTE[1], "#a7b4ba"], height=230,
                           labels={"participation": "Bridging between communities (0 = one community, 1 = spread over many)",
                                   "group": ""})
        bridges.update_layout(showlegend=False)
        chart(bridges)
        st.markdown(step["body"] + " *See the map in **Topic network**.*")

    st.subheader("What this means")
    conclusions.append("These are associations within one field and period under today's topic labels. "
                       "A high score means growing attention, not scientific importance.")
    st.markdown("\n".join(f"- {line}" for line in conclusions))

with landscape:
    st.subheader("How research attention changes")
    howto("Pick up to five topics. <b>Publication count</b> shows raw volume; <b>Share of selected field</b> shows the "
          f"topic's slice of all papers in the field that year. The whole field grew {FIELD_RATIO:.1f}× over the "
          "period, so a rising count can still be a shrinking share. Open a topic below the chart for its description "
          "and example papers.")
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
                        st.caption(f"Examples from {SAMPLE} of works; not a complete topic bibliography.")
        st.download_button("Download displayed annual data", view.to_csv(index=False), "topic_comparison.csv", "text/csv")

with rankings:
    st.subheader("Compare indicators of growing attention")
    howto("Each indicator compares a topic's last three years with the three years before the <b>cutoff year</b>. "
          "<b>Publication growth</b>: papers now vs before (2× = doubled). <b>Relative growth</b>: topic growth factor "
          "divided by the field growth factor (1× = same pace, below 1× = losing share). <b>Acceleration</b>: how much the yearly "
          "growth rate rose or fell between the two periods (+10 pts = e.g. from 5% to 15% a year). <b>Composite</b>: "
          "a legacy comparison that counts the growth ordering twice. The exploratory score averages relative growth "
          "and acceleration percentiles equally. Use <b>Explain a topic</b> for the components.")
    left_control, right_control = st.columns([1, 2])
    cutoff = left_control.selectbox("Cutoff year", sorted(signals.cutoff.unique(), reverse=True))
    methods = [method for method in LABELS if method in signals and signals[method].notna().any()]
    method = right_control.selectbox("Ranking indicator", methods, index=methods.index("relative_growth"), format_func=LABELS.get)
    selected = signals[signals.cutoff == cutoff].copy()
    eligible = selected[selected.eligible].sort_values([method, "topic_id"], ascending=[False, True])
    st.caption(f"{len(eligible)} eligible topics · Two full windows of history before the cutoff · At least "
               f"{int(selected.threshold.iloc[0]):,} publications in the recent window")
    if eligible.empty:
        st.info("No topics meet the history and volume requirements at this cutoff. Their availability is shown below.")
    else:
        shown = eligible.head(15).iloc[::-1].copy()
        convert, axis_title, _ = READABLE[method]
        shown["value"], shown["label"] = convert(shown[method]), readable(shown, method)
        ranking = px.bar(shown, x="value", y="topic_name", orientation="h", text="label", height=500,
                         color_discrete_sequence=PALETTE, labels={"value": axis_title, "topic_name": ""},
                         hover_data={"label": False, "value": False, "recent_count": ":,"})
        ranking.update_traces(textposition="outside", cliponaxis=False)
        if method in ("growth", "relative_growth"):
            ranking.add_vline(x=1, line_dash="dot", line_color="#7d8c93",
                              annotation_text="no change" if method == "growth" else "same pace as the field",
                              annotation_position="top")
        elif method == "acceleration":
            ranking.add_vline(x=0, line_dash="dot", line_color="#7d8c93")
        ranking.update_xaxes(range=[min(0, shown.value.min() * 1.15), shown.value.max() * 1.15])
        chart(ranking)
        details = st.selectbox("Explain a topic", selected.topic_id.tolist(), format_func=lambda t: topic_names[t])
        row = selected[selected.topic_id == details].iloc[0]
        if not row.eligible:
            st.info(row.reason)
        else:
            parts = ("growth", "relative_growth", "acceleration")
            components = pd.DataFrame({"Indicator": [LABELS[x] for x in parts],
                                       "Value": [readable(selected[selected.topic_id == details], x).iloc[0] for x in parts],
                                       "Percentile": [row[f"{x}_percentile"] for x in parts]})
            st.metric("Relative-growth percentile", f"{row.relative_growth_percentile:.1f} / 100")
            st.dataframe(components, hide_index=True, width="stretch")
            st.caption("The primary ranking uses relative growth. Growth and relative growth have identical ordering.")
            with st.expander("Exploratory and legacy score comparisons"):
                st.write(f"Legacy composite: {row.composite:.1f}/100 (two growth components plus acceleration).")
                if "composite_candidate" in row and pd.notna(row.composite_candidate):
                    st.write(f"Exploratory 50/50 relative-growth–acceleration score: {row.composite_candidate:.1f}/100.")
        correlations = eligible[["growth", "relative_growth", "acceleration", "composite"]].corr(method="spearman")
        with st.expander("How much do the rankings agree?"):
            chart(px.imshow(correlations.rename(index=LABELS, columns=LABELS), zmin=-1, zmax=1,
                            color_continuous_scale="BrBG", text_auto=".2f", aspect="auto"))
    with st.expander("All topics, including eligibility explanations"):
        table = selected[["topic_name", "eligible", "reason", "recent_count"]].copy()
        for column in (m for m in ("growth", "relative_growth", "acceleration", "composite", "composite_candidate") if m in selected):
            table[LABELS[column]] = readable(selected, column)
        st.dataframe(table.rename(columns={"topic_name": "Topic", "eligible": "Eligible", "reason": "Why not eligible",
                                           "recent_count": "Papers, last 3 years"}),
                     hide_index=True, width="stretch")
        st.caption("The CSV download keeps the original log-scale values used in the calculations.")
    st.download_button("Download cutoff indicators", selected.to_csv(index=False), f"indicators_{cutoff}.csv", "text/csv")

with network_tab:
    st.subheader("Why look at topics as a network?")
    howto("Trends show <b>how much</b> each topic grows. The network shows <b>which topics are studied together</b>, "
          "so we can ask questions trends cannot answer: how the field is organised into research communities, whether "
          "attention moves from one community to another, which topics connect communities, and whether those "
          "connecting topics grow faster — the third question of our proposal. Each sentence below is computed "
          "from the data.")
    if not network:
        st.info(network_error or "This published dataset has no topic network yet. Run the pipeline again to compute it.")
    else:
        layer = st.radio("Link two topics when…", list(LAYER_LABELS), horizontal=True,
                         format_func={"co_assignment": "OpenAlex assigns both to the same paper",
                                      "citation": "papers of one cite papers of the other"}.get)
        layer_phrase = ("Topics are linked when OpenAlex assigns them to the same paper." if layer == "co_assignment"
                        else "Topics are linked when papers of one cite papers of the other.")
        corpus = ("a seeded sample within each publication year" if manifest.get("metadata_selection") == "random" else
                  "a random sample of works" if manifest.get("collection_mode") == "local_random_sample"
                  else "the bounded metadata corpus")
        st.caption(f"Links come from {corpus} ({manifest.get('metadata_records', 0):,} works), so this is not the "
                   "complete graph; link strengths depend on the sample size. Citations count only references whose "
                   "both works are in the sample.")
        latest = int(signals.cutoff.max())
        growth = signals[signals.cutoff == latest].set_index("topic_id")
        nodes = network["gold_network_nodes"]
        nodes = nodes[nodes.layer == layer].set_index("topic_id").join(
            growth[["relative_growth", "recent_count", "eligible"]], how="left")
        nodes["topic_name"] = nodes.index.map(lambda t: topic_names.get(t, t))
        pairs = network["gold_topic_pairs"]
        pairs = pairs[(pairs.layer == layer) & pairs.source_in_scope & pairs.target_in_scope]
        membership = story.community_labels(nodes, panel, pairs)
        nodes["community_label"] = membership
        order = [label for label in membership.value_counts().index if label != story.UNLINKED] + [story.UNLINKED]
        colors = {label: COMMUNITY_COLORS[i % len(COMMUNITY_COLORS)] for i, label in enumerate(order)}
        colors[story.UNLINKED] = "#c4cdd1"

        step = story.map_step(membership, layer_phrase)
        st.markdown("#### 1 · " + step["title"])
        links = pairs.assign(a=pairs[["source", "target"]].min(axis=1), b=pairs[["source", "target"]].max(axis=1)) \
            .groupby(["a", "b"], as_index=False).works.sum().sort_values(["works", "a", "b"], ascending=[False, True, True])
        if links.empty:
            st.info("No links between topics in the selected field were observed for this link type.")
        else:
            st.markdown(step["body"] + " Each dot is a topic (size = recent papers), colour = community, "
                        "lines = the strongest links. Hover a dot for its name.")
            if "community_ari" in nodes and "stability_method" in nodes and nodes.stability_method.eq("work_resampling").all():
                stable = story.stability_step(nodes.community_ari.iloc[0], nodes.community_stability)
                (st.warning if stable["level"] == "unstable" else st.markdown)(stable["text"])
            with st.expander("How are the communities found and named?"):
                st.markdown(f"""1. **Links.** Two topics are linked by the number of sample papers that connect them ({layer_phrase[0].lower() + layer_phrase[1:].rstrip('.')}).
2. **Grouping.** The Louvain algorithm splits topics into groups so that links inside groups are much denser than a random network with the same topics would give (it maximises *modularity*). Nobody chooses the groups by hand.
3. **Consensus.** Louvain is randomised, so it is run 30 times; two topics end up together when at least half of the runs put them together.
4. **Names.** Communities are numbered by size (C1 = largest) and named after their *hub*, the member with the most links inside the community; +N counts the other members. Names are only labels and are recomputed for every dataset, so C1 in another sample may be a different group.
5. **Stability check.** Half of the linking papers are dropped at random 20 times and the grouping is repeated. ARI measures agreement with the published grouping (1 = identical, 0 = chance). A topic that keeps fewer than {story.UNSTABLE_TOPIC:.0%} of its community mates is a *border topic*, drawn as a hollow ring.""")
            shown = st.slider("Strongest links shown", 10, max(10, len(links)), min(150, len(links)))
            visible = links.head(shown)
            positions = layout(tuple(visible.itertuples(index=False, name=None)),
                               tuple(sorted(nodes.community.astype(int).items())), manifest["dataset_id"], layer)
            drawn = nodes[nodes.index.isin(positions)]
            xs, ys = [], []
            for a, b in zip(visible.a, visible.b, strict=True):
                xs += [positions[a][0], positions[b][0], None]
                ys += [positions[a][1], positions[b][1], None]
            figure = go.Figure(go.Scatter(x=xs, y=ys, mode="lines", line={"width": .6, "color": "#b7c6cc"},
                                          hoverinfo="skip", showlegend=False))
            biggest = max(drawn.recent_count.fillna(0).clip(lower=1).max() ** .5, 1)
            for label in [lab for lab in order if lab in set(drawn.community_label)]:
                group = drawn[drawn.community_label == label]
                size = group.recent_count.fillna(0).clip(lower=1) ** .5
                figure.add_trace(go.Scatter(
                    x=[positions[t][0] for t in group.index], y=[positions[t][1] for t in group.index],
                    mode="markers", name=label, legendgroup="colour",
                    legendgrouptitle_text="Colour = community" if label == order[0] else None,
                    marker={"size": 6 + 24 * size / biggest, "color": colors[label],
                            "symbol": ["circle-open" if value < story.UNSTABLE_TOPIC else "circle"
                                       for value in group.get("community_stability", pd.Series(1.0, group.index))
                                       .fillna(1.0)],
                            "line": {"width": 1.5, "color": colors[label]}},
                    text=group.topic_name,
                    customdata=group.reindex(columns=["participation", "relative_growth", "community_stability"])
                    .to_numpy(),
                    hovertemplate="<b>%{text}</b><br>Bridging: %{customdata[0]:.2f}"
                                  "<br>Relative growth: %{customdata[1]:.2f}"
                                  "<br>Stays with its community: %{customdata[2]:.0%} of samples<extra></extra>"))
            # Label the topic each community is named after, so map labels and legend agree.
            anchors = drawn[(drawn.community_label != story.UNLINKED) & drawn.apply(
                lambda r: r.community_label.split(" · ", 1)[1].rsplit(" (+", 1)[0] == r.topic_name, axis=1)]
            for topic, item in anchors.iterrows():
                figure.add_annotation(x=positions[topic][0], y=positions[topic][1],
                                      text=f"<b>{item.community_label.split(' · ')[0]}</b> · {item.topic_name}",
                                      showarrow=False, yshift=18, font={"size": 11, "color": "#173b46"},
                                      bgcolor="rgba(255,255,255,.75)")
            for symbol, name in (("circle", "Filled: core member of its community"),
                                 ("circle-open", "Ring: border topic, switches community in resamples")):
                figure.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=name, legendgroup="shape",
                                            legendgrouptitle_text="Shape" if symbol == "circle" else None,
                                            marker={"symbol": symbol, "size": 11, "color": "#6b7b82",
                                                    "line": {"width": 1.5, "color": "#6b7b82"}}))
            figure.update_xaxes(visible=False)
            figure.update_yaxes(visible=False)
            figure.update_layout(height=620, legend={"orientation": "h", "y": -0.02, "yanchor": "top",
                                                     "font": {"size": 12}})
            chart(figure)
            st.caption(f"Showing {len(drawn)} of {len(nodes)} topics, those touched by the strongest links. Dot size = "
                       "papers in the last three years; each community's hub is labelled. Hover any dot "
                       "for its name, bridging and growth.")
            with st.expander("Which topics are in each community?"):
                members = (nodes.sort_values("recent_count", ascending=False).groupby("community_label")
                           .agg(Topics=("topic_name", "size"), Members=("topic_name", lambda n: ", ".join(n)))
                           .reindex(order).dropna().reset_index().rename(columns={"community_label": "Community"}))
                st.dataframe(members, hide_index=True, width="stretch")

        shares = story.community_shares(panel, membership)
        if not shares.empty:
            step = story.shift_step(shares)
            st.markdown("#### 2 · " + step["title"])
            st.markdown(step["body"] + " Membership comes from the network of all years and is held fixed over time.")
            left, right = st.columns([3, 2])
            with left:
                # Diverging bars: the change in share itself, which is what the text reports.
                order_change = step["change"].sort_values().index.tolist()
                frame = pd.DataFrame({"label": order_change,
                                      "change": [step["change"][x] for x in order_change],
                                      "start": [step["early"][x] for x in order_change],
                                      "end": [step["late"][x] for x in order_change]})
                frame["colour"] = np.where(frame.change >= story.SHARE_SHIFT, PALETTE[0],
                                           np.where(frame.change <= -story.SHARE_SHIFT, PALETTE[3], "#a7b4ba"))
                frame["short"] = frame.label.str.rsplit(" (+", n=1).str[0]
                shift = go.Figure(go.Bar(
                    x=frame.change, y=frame.short, orientation="h", marker_color=frame.colour,
                    text=[f"{c:+.1f} pp" for c in frame.change], textposition="outside", cliponaxis=False,
                    customdata=frame[["start", "end"]].to_numpy(),
                    hovertemplate="<b>%{y}</b><br>%{customdata[0]:.1f}% → %{customdata[1]:.1f}% of all papers"
                                  "<br>change %{x:+.1f} pp<extra></extra>"))
                reach = max(frame.change.abs().max(), story.SHARE_SHIFT) * 1.5
                shift.add_vline(x=0, line_color="#7d8c93")
                shift.update_xaxes(range=[-reach, reach], zeroline=False, title="Change in share of all papers (pp)")
                shift.update_layout(height=60 + 55 * len(order_change), showlegend=False,
                                    title={"text": "Who gained and who lost", "font": {"size": 14}})
                chart(shift)
            with right:
                composition = shares.assign(community=shares.community_label.str.split(" · ").str[0])
                stack = px.area(composition, x="year", y="share", color="community_label", color_discrete_map=colors,
                                category_orders={"community_label": order},
                                custom_data=["community_label"],
                                labels={"year": "", "share": "Share of all papers (%)"})
                stack.update_traces(line={"width": 0.5},
                                    hovertemplate="%{customdata[0]}<br>%{x}: %{y:.1f}%<extra></extra>")
                stack.update_layout(height=60 + 55 * len(order_change), showlegend=False,
                                    title={"text": "The whole field, by community", "font": {"size": 14}})
                stack.update_yaxes(range=[0, 100])
                for label in order:
                    last_year = composition[composition.community_label == label].sort_values("year")
                    if last_year.empty:
                        continue
                    stack.add_annotation(x=last_year.year.iloc[-1], showarrow=False, xanchor="left", xshift=4,
                                         y=composition[(composition.year == last_year.year.iloc[-1])
                                                       & (composition.community_label.map(order.index)
                                                          <= order.index(label))].share.sum()
                                         - last_year.share.iloc[-1] / 2,
                                         text=label.split(" · ")[0], font={"size": 11, "color": colors[label]})
                stack.update_xaxes(range=[composition.year.min(), composition.year.max() + 0.8], dtick=2)
                chart(stack)

        st.markdown("#### 3 · Bridges: topics that connect communities")
        table = story.bridges(pairs, membership, nodes)
        if not table.empty:
            strongest = table.iloc[0]
            st.markdown(f"**Bridging** (0–1) is high when a topic's links are spread over several communities instead "
                        f"of staying in its own. The strongest bridge is *{strongest.Topic}* "
                        f"(bridging {strongest.Bridging:.2f}); its links go to {strongest['Links go to']}.")
            table["Own community"] = table["Own community"].str.split(" · ").str[0]
            table["Growth vs field"] = np.exp(table["Relative growth"])
            st.dataframe(table.drop(columns=["topic_id", "Relative growth"]), hide_index=True, width="stretch",
                         column_config={
                             "Topic": st.column_config.TextColumn(width="large"),
                             "Own community": st.column_config.TextColumn("Community", width="small"),
                             "Bridging": st.column_config.ProgressColumn(format="%.2f", min_value=0, max_value=1,
                                                                         width="small"),
                             "Links go to": st.column_config.TextColumn(
                                 width="medium", help="Share of the topic's links that go to each community"),
                             "Growth vs field": st.column_config.NumberColumn(
                                 format="%.2f×", width="small",
                                 help="Topic growth factor divided by field growth factor over the comparison windows")})
            st.caption("Community codes match the map legend above.")
        with st.expander("Explore the neighbours of any topic"):
            options = nodes.sort_values("topic_name").index.tolist()
            bridge = nodes.participation.fillna(-1).idxmax()
            focus = st.selectbox("Neighbouring topics of", options, index=options.index(bridge),
                                 format_func=lambda t: topic_names.get(t, t),
                                 help="Starts with the strongest bridging topic.")
            all_pairs = network["gold_topic_pairs"]
            all_pairs = all_pairs[all_pairs.layer == layer]
            outgoing = all_pairs[all_pairs.source == focus].rename(columns={"target": "neighbour", "target_name": "name",
                                                                             "target_in_scope": "in_field"})
            incoming = all_pairs[all_pairs.target == focus].rename(columns={"source": "neighbour", "source_name": "name",
                                                                             "source_in_scope": "in_field"})
            neighbours = (pd.concat([outgoing, incoming])[["neighbour", "name", "in_field", "works"]]
                          .groupby(["neighbour", "name", "in_field"], as_index=False).works.sum()
                          .sort_values(["works", "neighbour"], ascending=[False, True]).head(15))
            row = nodes.loc[focus]
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Community", row.community_label.split(" · ")[0])
            m2.metric("Bridging", "—" if pd.isna(row.participation) else f"{row.participation:.2f}")
            m3.metric("Links outside field", "—" if pd.isna(row.external_share) else f"{row.external_share:.0%}")
            m4.metric("Linked topics", int(row.degree))
            st.dataframe(neighbours.rename(columns={"name": "Topic", "in_field": "In selected field", "works": "Shared works"
                                                    if layer == "co_assignment" else "Citations"}).drop(columns="neighbour"),
                         hide_index=True, width="stretch")

        position = story.network_position(network["gold_network_nodes"], signals, network["gold_network_evaluation"],
                                          layer=layer)
        st.markdown("#### 4 · " + (story.network_step(position, intro=False)["title"] if position
                                   else "Do bridging topics grow faster?"))
        if position:
            st.markdown(story.network_step(position, intro=False)["body"])
        metric_choice = st.radio("Network measure to test",
                                 [m for m in METRIC_LABELS if layer == "co_assignment" or m != "external_share"],
                                 format_func=METRIC_LABELS.get, horizontal=True)
        history_error = None
        try:
            history_table = network_history(manifest["dataset_id"], manifest["fingerprint"], manifest.get("tables")) if not DEMO else \
                frames.get("gold_network_history")
        except Exception:
            history_table, history_error = None, "Network history could not be loaded. Check warehouse permissions/availability and refresh."
            st.error(history_error)
        if history_table is None or history_table.empty:
            if not history_error:
                st.info("This release has no per-topic history yet; rerun the pipeline to see the comparison by thirds.")
        else:
            split = story.thirds(history_table, metric_choice, METRIC_LABELS[metric_choice], layer)
            st.markdown(story.thirds_step(split))
            split["text"] = split.change.map(lambda v: f"{v:+.0f}%")
            bars = px.bar(split, x="third", y="change", color="by", barmode="group", text="text",
                          category_orders={"third": list(story.THIRDS),
                                           "by": ["Publication growth", METRIC_LABELS[metric_choice]]},
                          color_discrete_sequence=[PALETTE[0], PALETTE[1]], height=360,
                          labels={"third": "Topics sorted at the cutoff into…", "by": "Sorted by",
                                  "change": "Later change in share of the field (%)"},
                          hover_data={"topics": True, "text": False})
            bars.update_traces(textposition="outside", cliponaxis=False)
            bars.add_hline(y=0, line_color="#7d8c93")
            bars.update_layout(legend={"orientation": "h", "y": 1.12, "x": 0})
            chart(bars)
            st.caption("Later change in share = the topic's share of the field in the two years after the cutoff "
                       "compared with the two years up to it (typical value across topics and cutoffs). A useful "
                       "early signal makes a staircase: the top third clearly above the bottom third.")
        evaluation_network = network["gold_network_evaluation"]
        evaluation_network = evaluation_network[evaluation_network.layer == layer].copy()
        with st.expander("Historical check, all numbers"):
            numbers = evaluation_network.assign(Measure=evaluation_network.metric.map(METRIC_LABELS))
            numbers = numbers[["cutoff", "Measure", "topics", "spearman_outcome", "partial_given_growth", "status"]]
            st.dataframe(numbers.rename(columns={"cutoff": "Cutoff", "topics": "Topics",
                                                 "spearman_outcome": "Spearman ρ with later share change",
                                                 "partial_given_growth": "Partial ρ beyond growth",
                                                 "status": "Status"}),
                         hide_index=True, width="stretch",
                         column_config={"Cutoff": st.column_config.NumberColumn(format="%d"),
                                        "Spearman ρ with later share change": st.column_config.NumberColumn(format="%.2f"),
                                        "Partial ρ beyond growth": st.column_config.NumberColumn(format="%.2f")})
            st.caption("The same test as one number per cutoff: Spearman ρ (1 = network position orders topics exactly "
                       "by their later share change, 0 = no relation) and the partial ρ once publication growth is "
                       "accounted for. These are the values quoted in the text above.")
        st.download_button("Download network metrics", nodes.reset_index().to_csv(index=False),
                           f"network_{layer}.csv", "text/csv")

with evidence:
    st.subheader("Historical test of the indicators")
    howto("Pretend it is an earlier year (the cutoff), score topics with only data up to then, and check whether the "
          "top-scored topics gained share in the next two years. <b>Spearman</b> near 1 means the ranking matched what "
          "happened; near 0 means no relation. Current publication volume is a simple baseline to beat.")
    threshold = st.select_slider("Minimum recent publication count", options=sorted(evaluation.threshold.unique()), value=100)
    ev = primary_evaluation(evaluation)
    if "evaluation_set" in evaluation and evaluation.evaluation_set.eq("horizon_sensitivity").any():
        experiment = st.radio("Evaluation period", ["Primary comparison", "Outcome-horizon sensitivity"], horizontal=True)
        if experiment == "Outcome-horizon sensitivity":
            sensitivity = evaluation[evaluation.evaluation_set == "horizon_sensitivity"]
            horizon = st.selectbox("Outcome horizon (years)", sorted(sensitivity.horizon.unique()))
            ev = sensitivity[sensitivity.horizon == horizon].copy()
            st.caption("Horizons use the same feasible cutoffs. These comparisons were predefined, not selected for performance.")
    ev = ev[ev.threshold == threshold].copy()
    ev["Indicator"] = ev.method.map(LABELS)
    metric = st.radio("Evaluation measure", ["Spearman correlation", "Top-ten overlap"], horizontal=True)
    column = "spearman" if metric == "Spearman correlation" else "top_k_overlap"
    evaluation_chart = px.line(ev, x="cutoff", y=column, color="Indicator", markers=True,
                               color_discrete_sequence=PALETTE,
                               labels={"cutoff": "Historical cutoff year", column: metric})
    evaluation_chart.update_xaxes(dtick=1, tickformat="d")
    evaluation_chart.update_yaxes(range=[-1, 1] if column == "spearman" else [0, 1])
    chart(evaluation_chart)
    st.caption("All inspected cutoffs are retrospective comparisons. Overlapping outcome windows are not independent tests. "
               "When fewer than ten topics qualify, overlap uses the available number k.")
    if "random_overlap_lower" in ev:
        st.caption("Random-overlap lower/upper columns give the central 95% range for uniformly selecting k topics; "
                   "this is a reference distribution, not a confidence interval for the method.")
    with st.expander("All numbers"):
        st.dataframe(ev.drop(columns=["dataset_id"], errors="ignore"), hide_index=True, width="stretch")
    st.markdown("""**Definitions**

- Publication growth compares the latest three-year total with the preceding three-year total, using a log ratio and one-publication smoothing.
- Relative growth subtracts the growth of the complete selected field.
- Acceleration compares the slopes of annual log counts in those two windows.
- Relative growth is the primary ranking. The legacy composite duplicates the growth ordering; the exploratory candidate averages relative-growth and acceleration percentiles equally.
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
