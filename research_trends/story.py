"""Facts behind the explorer's "Key findings" tab, computed from the published Gold tables."""

from __future__ import annotations

import numpy as np
import pandas as pd

WINDOW = 3


def field_totals(panel: pd.DataFrame) -> pd.Series:
    return panel.groupby("year").field_n.first().sort_index()


def window_change(panel: pd.DataFrame, window: int = WINDOW) -> pd.DataFrame:
    """Average yearly count and share in the first and last `window` years, per topic."""
    years = sorted(panel.year.unique())
    early, late = years[:window], years[-window:]

    def summary(span):
        rows = panel[panel.year.isin(span)].groupby(["topic_id", "topic_name"])[["n", "field_n"]].sum()
        return pd.DataFrame({"n": rows.n / len(span), "share": rows.n / rows.field_n * 100})

    first, last = summary(early), summary(late)
    out = first.join(last, lsuffix="_early", rsuffix="_late", how="inner").reset_index()
    out["count_change"] = out.n_late / out.n_early - 1
    out["share_change"] = out.share_late - out.share_early
    out.attrs.update(early=f"{early[0]}–{early[-1]}", late=f"{late[0]}–{late[-1]}")
    return out


def share_paradox(panel: pd.DataFrame) -> pd.Series | None:
    """The topic whose count grew while its share fell the most: the clearest case for using share."""
    change = window_change(panel)
    grew = change[change.count_change > 0].sort_values(["share_change", "topic_id"])
    if grew.empty or grew.share_change.iloc[0] >= 0:
        return None
    row = grew.iloc[0].copy()
    row["early"], row["late"] = change.attrs["early"], change.attrs["late"]
    return row


def gainers(signals: pd.DataFrame, k: int = 8) -> pd.DataFrame:
    """Fastest share gainers at the latest cutoff, flagged by whether they are also among the largest topics."""
    latest = signals[(signals.cutoff == signals.cutoff.max()) & signals.eligible]
    largest = set(latest.nlargest(k, "recent_count").topic_id)
    top = latest.sort_values(["relative_growth", "topic_id"], ascending=[False, True]).head(k).copy()
    top["among_largest"] = top.topic_id.isin(largest)
    return top


def backtest(evaluation: pd.DataFrame, threshold: int = 100) -> pd.DataFrame:
    """Mean historical agreement of each indicator with the later share change."""
    thresholds = sorted(evaluation.threshold.unique())
    chosen = threshold if threshold in thresholds else thresholds[len(thresholds) // 2]
    rows = evaluation[(evaluation.threshold == chosen) & evaluation.spearman.notna()]
    out = (rows.groupby("method")[["spearman", "top_k_overlap", "random_expected_overlap"]].mean()
           .join(rows.groupby("method").spearman.agg(spearman_min="min", spearman_max="max"))
           .sort_values("spearman", ascending=False).reset_index())
    out.attrs.update(threshold=chosen, cutoffs=sorted(rows.cutoff.unique()),
                     per_cutoff=rows.pivot_table(index="cutoff", columns="method", values="spearman"))
    return out


def network_position(nodes: pd.DataFrame, signals: pd.DataFrame, network_evaluation: pd.DataFrame,
                     k: int = 10, layer: str = "co_assignment") -> dict | None:
    """Where the fastest growers sit in the topic network, and whether position adds to growth historically."""
    latest = signals[(signals.cutoff == signals.cutoff.max()) & signals.eligible].set_index("topic_id")
    layer_nodes = nodes[nodes.layer == layer].set_index("topic_id")
    joined = layer_nodes.join(latest[["topic_name", "relative_growth"]], how="inner").dropna(subset=["participation"])
    if len(joined) < 2 * k:
        return None
    joined["group"] = "Other topics"
    joined.loc[joined.relative_growth.rank(ascending=False, method="first") <= k, "group"] = f"Top {k} growers"
    top = joined[joined.group != "Other topics"]
    history = network_evaluation[(network_evaluation.layer == layer) & (network_evaluation.metric == "participation")]
    return {
        "nodes": joined.reset_index(),
        "communities_with_top": int(top.community.nunique()),
        "communities": int(joined.community.nunique()),
        "median_top": float(top.participation.median()),
        "median_other": float(joined[joined.group == "Other topics"].participation.median()),
        "spearman": float(history.spearman_outcome.mean()) if len(history) else float("nan"),
        "partial": float(history.partial_given_growth.mean()) if len(history) else float("nan"),
        "partials": history.sort_values("cutoff").partial_given_growth.tolist(),
        "k": k,
    }


# Wording rules. Every qualitative claim in the findings tab comes from one of these thresholds, so a different
# sample or release changes the sentence instead of leaving a claim the numbers no longer support.
MARGIN = 0.1  # difference in Spearman treated as "clearly better/worse"
NEGLIGIBLE = 0.1  # partial correlation treated as "adds nothing"
BRIDGE_MARGIN = 0.05  # difference in median participation treated as "more/less bridging"
FIELD_CHANGE = 1.5  # field growth ratio treated as substantial


def strength(rho: float) -> str:
    """Plain-language size of a Spearman correlation."""
    if pd.isna(rho):
        return "no measurable relation"
    size = abs(rho)
    word = ("no clear relation" if size < 0.2 else "a weak relation" if size < 0.4
            else "a moderate relation" if size < 0.6 else "a strong relation")
    return word if size < 0.2 or rho > 0 else f"{word} in the opposite direction"


MIN_CUTOFFS = 3  # historical cutoffs needed before a consistent effect can be claimed


def consistent(values, mean: float) -> bool:
    """True when every historical cutoff agrees in sign with the mean (and there are enough of them)."""
    values = [v for v in values if not pd.isna(v)]
    return len(values) >= MIN_CUTOFFS and all(v * mean > 0 for v in values)


def verdict(diff_mean: float, diffs=None) -> str:
    """'better', 'worse', 'mixed' (large on average but not in every cutoff) or 'same'."""
    if abs(diff_mean) < MARGIN:
        return "same"
    if diffs is not None and not consistent(diffs, diff_mean):
        return "mixed"
    return "better" if diff_mean > 0 else "worse"


def _compare(a: float, b: float, better: str, same: str, worse: str, diffs=None, mixed: str | None = None) -> str:
    result = verdict(a - b, diffs)
    return {"better": better, "worse": worse, "same": same, "mixed": mixed or same}[result]


def field_step(panel: pd.DataFrame) -> dict:
    field = field_totals(panel)
    ratio = field.iloc[-1] / field.iloc[0]
    first, last = int(field.index[0]), int(field.index[-1])
    paradox = share_paradox(panel)
    body = (f"From {first} to {last} the number of papers per year in the field went from **{int(field.iloc[0]):,}** "
            f"to **{int(field.iloc[-1]):,}**. ")
    if ratio >= FIELD_CHANGE:
        title = f"The whole field grew {ratio:.1f}× — so raw counts mislead"
        conclusion = (f"**Measure topics against the field**, not by raw counts: the field grew {ratio:.1f}× "
                      f"in {last - first} years.")
    elif ratio <= 1 / FIELD_CHANGE:
        title = f"The whole field shrank to {ratio:.0%} of its size — so raw counts mislead"
        conclusion = "**Measure topics against the field**, not by raw counts: the field itself shrank."
    else:
        title = f"The field changed only {ratio:.1f}× — counts and shares tell a similar story"
        conclusion = "Field size changed little, so counts and shares lead to similar conclusions here."
    if paradox is not None:
        body += (f"*{paradox.topic_name}* went from {paradox.n_early:,.0f} to {paradox.n_late:,.0f} papers a year "
                 f"({paradox.count_change:+.0%}), yet its share of the field fell from {paradox.share_early:.1f}% "
                 f"to {paradox.share_late:.1f}%. **That is why every indicator here measures growth relative to "
                 "the field.**")
    else:
        body += "No topic grew in count while losing share, so here counts and shares agree on direction."
    return {"title": title, "body": body, "conclusion": conclusion, "paradox": paradox, "field": field}


def gainers_step(top: pd.DataFrame) -> dict:
    k, large = len(top), int(top.among_largest.sum())
    if large * 2 <= k:
        title = "The fastest growers are mostly not the biggest topics"
    else:
        title = "The fastest growers are mostly also the biggest topics"
    names = ", ".join(top.topic_name.head(2)) + f" and {top.topic_name.iloc[2]}" if k >= 3 else ", ".join(top.topic_name)
    body = (f"Topics ranked by how much faster they grew than the field in the last three years. **{large} of {k}** "
            f"are also among the {k} largest topics. The strongest gains are in {names}.")
    return {"title": title, "body": body}


def backtest_step(scores: pd.DataFrame, labels: dict) -> dict:
    by = scores.set_index("method").spearman
    indicators = by.drop("volume", errors="ignore")
    best = indicators.idxmax()
    cutoffs = scores.attrs.get("cutoffs", [])
    years = ", ".join(str(c) for c in cutoffs[:-1]) + f" and {cutoffs[-1]}" if len(cutoffs) > 1 else \
        ", ".join(map(str, cutoffs))
    body = (f"We pretended it was {years}, scored topics with only the data available then, and checked which topics "
            f"gained share in the next two years. **{labels[best]}** ranked them best, with "
            f"{strength(by[best])} to what happened (ρ = {by[best]:.2f})")
    title = f"Would we have seen it coming? {labels[best]} shows {strength(by[best])}"
    conclusion = f"**{labels[best]}** has {strength(by[best])} to later share change"
    per_cutoff = scores.attrs.get("per_cutoff")

    def diffs(a, b):
        if per_cutoff is None or a not in per_cutoff or b not in per_cutoff:
            return None
        return (per_cutoff[a] - per_cutoff[b]).tolist()

    if "volume" in by:
        versus = _compare(by[best], by.volume, "clearly better than", "about as good as", "worse than",
                          diffs(best, "volume"), "better on average, but not in every year, than")
        body += f", {versus} simply picking the biggest topics (ρ = {by.volume:.2f})"
        title = _compare(by[best], by.volume, "Would we have seen it coming? Growth signals beat picking the biggest topics",
                         "Would we have seen it coming? Growth signals do no better than picking the biggest topics",
                         "Would we have seen it coming? Picking the biggest topics works better",
                         diffs(best, "volume"),
                         "Would we have seen it coming? Growth signals help in some years, not all")
        conclusion += f", {versus} topic size alone"
    body += ". "
    if "acceleration" in by:
        body += f"**Acceleration** shows {strength(by.acceleration)} (ρ = {by.acceleration:.2f}). "
        conclusion += f"; acceleration shows {strength(by.acceleration)}"
    if {"composite", "growth"} <= set(by.index):
        body += "The composite score is " + _compare(by.composite, by.growth, "better than", "no better than",
                                                       "worse than", diffs("composite", "growth"),
                                                       "not consistently different from") + " plain growth. "
    if {"growth", "relative_growth"} <= set(by.index) and abs(by.growth - by.relative_growth) < 1e-9:
        body += "Relative growth gives exactly the same order as growth: subtracting the field's growth shifts every topic equally. "
    return {"title": title, "body": body, "conclusion": conclusion + "."}


def network_step(position: dict, intro: bool = True) -> dict:
    diff = position["median_top"] - position["median_other"]
    bridging = ("bridge more than" if diff >= BRIDGE_MARGIN else "bridge less than" if diff <= -BRIDGE_MARGIN
                else "bridge about as much as")
    where = (f"all come from one of the {position['communities']} communities" if position["communities_with_top"] == 1
             else f"come from **{position['communities_with_top']}** of the {position['communities']} communities")
    partial = position["partial"]
    if pd.isna(partial) or abs(partial) < NEGLIGIBLE:
        adds, title = "it adds nothing", "Does being a bridge between research communities help? Not beyond growth"
        conclusion = ("**Network position is descriptive, not predictive** here: it shows where topics sit, but adds "
                      "nothing to growth for forecasting.")
    elif not consistent(position.get("partials", []), partial):
        adds = ("there is no consistent extra signal: the effect changes size or sign between cutoff years ("
                + ", ".join("—" if pd.isna(v) else f"{v:.2f}" for v in position.get("partials", [])) + ")")
        title = "Does being a bridge between research communities help? No consistent effect beyond growth"
        conclusion = ("**Network position shows no consistent forecasting value** beyond growth; it is descriptive "
                      "here.")
    elif partial > 0:
        adds, title = "it still adds some information", "Being a bridge between communities adds something beyond growth"
        conclusion = "**Network position adds some forecasting information** beyond growth."
    else:
        adds, title = "it points the other way", "Bridging topics grow less than their growth alone suggests"
        conclusion = "**Bridging is a negative signal** once growth is known."
    body = (f"Topics that OpenAlex often assigns to the same paper form **{position['communities']} research communities**. "
            if intro else "")
    body += (f"The top {position['k']} growers {where} and {bridging} other topics (median bridging "
            f"{position['median_top']:.2f} vs {position['median_other']:.2f}). In the historical test bridging shows "
            f"{strength(position['spearman'])} to later growth (ρ = {position['spearman']:.2f}); once a topic's own "
            f"growth is known, {adds} (partial ρ = {partial:.2f}).")
    return {"title": title, "body": body, "conclusion": conclusion}


# ---- Topic network tab -------------------------------------------------------------------------------------------
SHARE_SHIFT = 1.0  # percentage points of field share treated as a real gain or loss for a community
UNLINKED = "Not linked to other topics"


def community_labels(nodes: pd.DataFrame, panel: pd.DataFrame, pairs: pd.DataFrame | None = None) -> pd.Series:
    """Readable community name per topic: its number and its hub, the member with the most links inside the community
    (the largest member when no links are given). Single-topic communities are 'unlinked'."""
    size = panel.groupby("topic_id").n.sum()
    names = panel.groupby("topic_id").topic_name.first()
    members = nodes[["community"]].join(size.rename("n")).join(names.rename("topic_name"))
    members["inner"] = 0.0
    if pairs is not None and len(pairs):
        both = pd.concat([pairs[["source", "target", "works"]],
                          pairs.rename(columns={"source": "target", "target": "source"})[["source", "target", "works"]]])
        both = both[both.source.map(members.community) == both.target.map(members.community)]
        members["inner"] = both.groupby("source").works.sum().reindex(members.index).fillna(0.0)
    labels = {}
    for community, group in members.groupby("community"):
        if len(group) == 1:
            labels[community] = UNLINKED
        else:
            hub = group.sort_values(["inner", "n", "topic_name"], ascending=[False, False, True]).topic_name.iloc[0]
            labels[community] = f"C{int(community)} · {hub} (+{len(group) - 1})"
    return members.community.map(labels).rename("community_label")


def community_shares(panel: pd.DataFrame, membership: pd.Series) -> pd.DataFrame:
    """Yearly share of the whole field held by each community, from the complete panel."""
    frame = panel.merge(membership.rename("community_label"), left_on="topic_id", right_index=True)
    frame = frame[frame.community_label != UNLINKED]
    out = frame.groupby(["community_label", "year"]).agg(n=("n", "sum"), field_n=("field_n", "first")).reset_index()
    out["share"] = out.n / out.field_n * 100
    return out


STABLE_ARI, USABLE_ARI = 0.8, 0.6  # agreement of half-sample groupings with the published one
UNSTABLE_TOPIC = 0.7  # topics keeping fewer of their community mates than this are marked as uncertain


def stability_step(ari: float, stability: pd.Series) -> dict:
    """How much the community split can be trusted, from the half-sample check."""
    uncertain = int((stability < UNSTABLE_TOPIC).sum())
    if pd.isna(ari):
        return {"level": "unknown", "text": "Community stability was not computed for this release."}
    if ari >= STABLE_ARI:
        level, verdict = "stable", "The split is **stable**"
    elif ari >= USABLE_ARI:
        level, verdict = "moderate", "The split is **moderately stable**: the core of each community holds"
    else:
        level, verdict = "unstable", ("The split is **not reproducible** in this sample, so treat these communities "
                                       "as a rough picture only")
    text = (f"{verdict} (when half of the linking papers are dropped at random, the grouping agrees with this one at "
            f"ARI {ari:.2f}; 1 = identical).")
    if uncertain:
        text += (f" {uncertain} topic{'s sit' if uncertain > 1 else ' sits'} on community borders and switch group in "
                 f"many of those samples; the map draws them as hollow rings.")
    return {"level": level, "text": text}


def map_step(membership: pd.Series, layer_phrase: str) -> dict:
    linked = membership[membership != UNLINKED]
    sizes = linked.value_counts()
    unlinked = int((membership == UNLINKED).sum())
    title = f"Topics fall into {len(sizes)} communities that are studied together"
    body = (f"{layer_phrase} An automatic clustering groups the {len(linked)} linked topics into **{len(sizes)} communities** "
            f"(groups of topics linked far more to each other than to the rest); "
            f"the largest, *{sizes.index[0]}*, holds {sizes.iloc[0]} topics.")
    if unlinked:
        body += f" {unlinked} topic{'s have' if unlinked > 1 else ' has'} no links to others in this sample."
    return {"title": title, "body": body}


def shift_step(shares: pd.DataFrame, window: int = WINDOW) -> dict:
    years = sorted(shares.year.unique())
    early = shares[shares.year.isin(years[:window])].groupby("community_label").share.mean()
    late = shares[shares.year.isin(years[-window:])].groupby("community_label").share.mean()
    change = (late - early).sort_values()
    span = f"{years[0]}–{years[window - 1]} to {years[-window]}–{years[-1]}"
    winners = change[change >= SHARE_SHIFT].sort_values(ascending=False)
    losers = change[change <= -SHARE_SHIFT]
    if len(winners) and len(losers):
        title = "Attention is moving between communities"
    elif len(winners) or len(losers):
        title = ("Some communities are gaining ground" if len(winners) else "Some communities are losing ground")
    else:
        title = "The balance between communities is stable"

    def listing(items):
        return ", ".join(f"*{label.split(' (+')[0]}* ({value:+.1f} pp)" for label, value in items.items())

    parts = []
    if len(winners):
        parts.append("**gained**: " + listing(winners))
    if len(losers):
        parts.append("**lost**: " + listing(losers))
    body = (f"Change in each community's share of all papers, {span} (averages of three years): " + "; ".join(parts)
            + "." if parts else
            f"No community's share of the field changed by {SHARE_SHIFT:.0f} percentage point or more from {span}.")
    steady = len(change) - len(winners) - len(losers)
    if parts and steady:
        body += f" {steady} other{'s' if steady > 1 else ''} changed by less than {SHARE_SHIFT:.0f} pp."
    body += " Shares use the complete yearly counts, not the sample."
    return {"title": title, "body": body, "change": change, "early": early, "late": late, "span": span}


def bridges(pairs: pd.DataFrame, membership: pd.Series, nodes: pd.DataFrame, k: int = 5) -> pd.DataFrame:
    """Strongest bridging topics and how their links split across communities."""
    linked = pd.concat([pairs[["source", "target", "works"]],
                        pairs.rename(columns={"source": "target", "target": "source"})[["source", "target", "works"]]])
    linked = linked[linked.source != linked.target]
    linked["community_label"] = linked.target.map(membership)
    split = linked.groupby(["source", "community_label"]).works.sum()
    top = nodes.dropna(subset=["participation"]).sort_values(["participation", "degree"], ascending=False).head(k)
    rows = []
    for topic, row in top.iterrows():
        share = (split.loc[topic] / split.loc[topic].sum()).sort_values(ascending=False) if topic in split.index \
            else pd.Series(dtype=float)
        rows.append({"topic_id": topic, "Topic": row.topic_name, "Own community": membership.get(topic),
                     "Bridging": row.participation,
                     "Links go to": " · ".join(f"{label.split(' · ')[0]} {value:.0%}" for label, value in share.head(4).items()),
                     "Relative growth": row.get("relative_growth")})
    return pd.DataFrame(rows)


# ---- Thirds: an intuitive view of the historical test ------------------------------------------------------------
THIRDS = ("Bottom third", "Middle third", "Top third")
WEAK_SPLIT, PARTIAL_SPLIT = 0.25, 0.75  # metric gap relative to the growth gap


def thirds(history: pd.DataFrame, metric: str, metric_label: str, layer: str = "co_assignment") -> pd.DataFrame:
    """At every historical cutoff, split eligible topics into thirds by growth and by a network metric, then report
    the typical later change in share for each third (geometric mean over topics and cutoffs, in percent)."""
    data = history[history.layer == layer].dropna(subset=[metric, "growth", "outcome"])
    rows = []
    for by, column in (("Publication growth", "growth"), (metric_label, metric)):
        for _, group in data.groupby("cutoff"):
            if len(group) < 3:
                continue
            third = pd.qcut(group[column].rank(method="first"), 3, labels=list(THIRDS))
            rows.append(group.assign(third=third, by=by)[["by", "third", "outcome"]])
    if not rows:
        return pd.DataFrame(columns=["by", "third", "change", "topics"])
    tidy = pd.concat(rows)
    out = tidy.groupby(["by", "third"], observed=True).outcome.agg(["mean", "count"]).reset_index()
    out["change"] = (np.exp(out["mean"]) - 1) * 100
    out.attrs.update(cutoffs=sorted(data.cutoff.unique()), metric_label=metric_label)
    return out.rename(columns={"count": "topics"}).drop(columns="mean")


def thirds_step(table: pd.DataFrame) -> str:
    label = table.attrs.get("metric_label", "the network measure")

    def gap(by):
        rows = table[table.by == by].set_index("third").change
        return rows.get("Top third", np.nan), rows.get("Bottom third", np.nan)

    g_top, g_bottom = gap("Publication growth")
    m_top, m_bottom = gap(label)
    if any(pd.isna(v) for v in (g_top, g_bottom, m_top, m_bottom)):
        return "Not enough topics to compare thirds."
    growth_gap, metric_gap = g_top - g_bottom, m_top - m_bottom
    ratio = abs(metric_gap) / abs(growth_gap) if growth_gap else np.nan
    verdict = ("barely separates future winners from losers" if ratio < WEAK_SPLIT
               else "separates them less clearly than growth" if ratio < PARTIAL_SPLIT
               else "separates them about as well as growth")
    cutoffs = table.attrs.get("cutoffs", [])
    span = f"{cutoffs[0]}–{cutoffs[-1]}" if cutoffs else "each cutoff"
    return (f"At every historical cutoff ({span}) topics were split into thirds, using only data up to that year. "
            f"Sorted by **publication growth**, the top third later changed its share by {g_top:+.0f}% and the bottom "
            f"third by {g_bottom:+.0f}% — a gap of {growth_gap:.0f} points. Sorted by **{label.lower()}**, the gap is "
            f"{metric_gap:+.0f} points ({m_top:+.0f}% vs {m_bottom:+.0f}%): it {verdict}.")
