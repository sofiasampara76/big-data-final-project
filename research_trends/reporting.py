"""Measured report sections rendered exclusively from a selected release's tables."""
from __future__ import annotations

import pandas as pd

from research_trends import story


def network_report(frames: dict[str, pd.DataFrame] | None, panel: pd.DataFrame, manifest: dict) -> str:
    header = "## Topic network: communities and later growth\n\n"
    if frames is None:
        return header + "This published release has no network outputs. No measurements from another release are substituted.\n"
    nodes = frames["gold_network_nodes"].copy()
    pairs = frames["gold_topic_pairs"]
    evaluation = frames["gold_network_evaluation"]
    names = panel.groupby("topic_id").topic_name.first()
    nodes["topic_name"] = nodes.topic_id.map(names)
    parts = [header, f"Dataset: `{manifest['dataset_id']}`. Links use {manifest['metadata_records']:,} retained metadata works. "
             f"Selection: {manifest.get('metadata_selection', 'see manifest')}; seed: {manifest.get('sampling_seed', 'not recorded')}. "
             "Annual quotas form a stratified sample; the citation graph includes only references whose two works were collected.\n"]
    for layer in ("co_assignment", "citation"):
        current = nodes[nodes.layer == layer].set_index("topic_id")
        selected = pairs[(pairs.layer == layer) & pairs.source_in_scope & pairs.target_in_scope]
        if current.empty or selected.empty:
            parts.append(f"### {layer}\n\nNo in-scope links were observed; community and predictive conclusions are unavailable.\n")
            continue
        membership = story.community_labels(current, panel, selected)
        members = current.assign(label=membership).groupby("label").agg(topics=("topic_name", "size"))
        ari = current.community_ari.dropna()
        ari_text = f"{ari.iloc[0]:.3f}" if len(ari) else "unavailable"
        parts.append(f"### {layer}\n\nCommunities use consensus Louvain (30 seeds). "
                     f"Mean ARI under 20 whole-work half samples: **{ari_text}**. "
                     "A citation survives a resample only if both endpoints survive.\n\n"
                     + members.to_markdown() + "\n")
        parts.append(story.stability_step(float(ari.iloc[0]) if len(ari) else float("nan"),
                                          current.community_stability)["text"] + "\n")
        bridges = current.dropna(subset=["participation"]).sort_values(
            ["participation", "topic_name"], ascending=[False, True]).head(5)
        parts.append("Highest observed participation:\n\n" + bridges[["topic_name", "participation", "betweenness"]]
                     .to_markdown(index=False, floatfmt=".3f") + "\n")
        ev = evaluation[evaluation.layer == layer]
        parts.append("Historical associations (each cutoff shown separately):\n\n" +
                     ev[["cutoff", "metric", "topics", "spearman_outcome", "partial_given_growth", "partial_status"]]
                     .to_markdown(index=False, floatfmt=".3f") + "\n")
        history = frames.get("gold_network_history")
        if history is not None:
            for metric, label in (("participation", "Community bridging"), ("betweenness", "Betweenness"),
                                  ("external_share", "Links outside the field")):
                if layer == "citation" and metric == "external_share":
                    continue
                thirds = story.thirds(history, metric, label, layer)
                parts.append(f"**{label}:** " + story.thirds_step(thirds) + "\n")
        shares = story.community_shares(panel, membership)
        if not shares.empty:
            parts.append("Community attention uses fixed all-years membership and complete annual counts.\n\n" +
                         story.shift_step(shares)["change"].rename("change_pp").to_frame().to_markdown(floatfmt=".3f") + "\n")
    parts.append("These are descriptive retrospective associations, not a trained forecasting model or significance tests. "
                 "Missing estimates are unavailable evidence. Sampling and incomplete citation coverage limit interpretation.\n")
    return "\n".join(parts)
