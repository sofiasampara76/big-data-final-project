"""Topic relationship networks built from the bounded metadata corpus.

Two layers connect research topics:

* ``co_assignment``: OpenAlex assigns up to three topics to a work. Two topics are linked
  once for every work that carries both of them. Secondary topics may lie outside the
  selected subfields, which shows how a topic connects to the rest of science.
* ``citation``: a work in one primary topic cites a work in another primary topic, with
  both works present in the bounded corpus. This layer is sparse, and it is not the full
  citation graph.

The bounded corpus is not a representative sample. Absolute edge weights and strengths
reflect its annual caps. The ratios (participation and external share) are more robust,
but they still describe only the collected works. Historical networks use works
published up to the cutoff year only.
"""
from __future__ import annotations

from collections.abc import Iterable
from hashlib import sha256

import networkx as nx
import numpy as np
import pandas as pd

from research_trends.analysis import indicators, share_outcome
from research_trends.config import ProjectConfig

LAYERS = ("co_assignment", "citation")
PAIR_COLUMNS = ["layer", "source", "target", "year", "works"]
NODE_METRICS = ("participation", "external_share", "betweenness", "strength")
EVALUATED_METRICS = ("participation", "external_share", "betweenness")


def _short(value: str | None, prefix: str) -> str:
    if not value:
        return ""
    tail = str(value).rstrip("/").rsplit("/", 1)[-1]
    return tail if tail.startswith(prefix) and tail[1:].isdigit() else ""


def works_from_records(records: Iterable[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Convert raw OpenAlex work records into the columns used by the network functions.

    Mirrors the Spark normalization: the primary topic falls back to the first listed
    topic, identifiers are shortened, and duplicate work IDs keep the first record.
    """
    works, names = [], {}
    for record in records:
        work_id = _short(record.get("id"), "W")
        topics = record.get("topics") or []
        primary = _short((record.get("primary_topic") or {}).get("id"), "T") or (
            _short(topics[0].get("id"), "T") if topics else "")
        if not work_id or not primary or record.get("publication_year") is None:
            continue
        topic_ids = list(dict.fromkeys(t for t in (_short(x.get("id"), "T") for x in topics) if t))
        for topic in topics:
            topic_id = _short(topic.get("id"), "T")
            if topic_id and topic_id not in names:
                subfield = topic.get("subfield") or {}
                names[topic_id] = {"topic_id": topic_id, "topic_name": topic.get("display_name") or topic_id,
                                   "subfield_id": str(subfield.get("id") or "").rsplit("/", 1)[-1],
                                   "subfield_name": subfield.get("display_name") or ""}
        works.append({"work_id": work_id, "year": int(record["publication_year"]), "topic_id": primary,
                      "topic_ids": topic_ids or [primary],
                      "referenced_works": list(dict.fromkeys(
                          w for w in (_short(x, "W") for x in record.get("referenced_works") or []) if w))})
    frame = pd.DataFrame(works, columns=["work_id", "year", "topic_id", "topic_ids", "referenced_works"])
    frame = frame.drop_duplicates("work_id").reset_index(drop=True)
    return frame, pd.DataFrame(list(names.values()), columns=["topic_id", "topic_name", "subfield_id", "subfield_name"])


def pair_counts(works: pd.DataFrame) -> pd.DataFrame:
    """Annual topic-pair counts for both layers (pandas version of the Spark aggregation).

    Co-assignment pairs are unordered (``source < target``). Citation pairs are directed
    from the citing topic to the cited topic. Pairs within one topic are excluded.
    """
    rows, future_citations = [], 0
    for work in works.itertuples(index=False):
        topics = sorted(set(work.topic_ids))
        for i, a in enumerate(topics):
            for b in topics[i + 1:]:
                rows.append(("co_assignment", a, b, int(work.year)))
    primary = {w.work_id: (w.topic_id, int(w.year)) for w in works.itertuples(index=False)}
    for work in works.itertuples(index=False):
        for cited in set(work.referenced_works):
            target = primary.get(cited)
            if target and target[0] != work.topic_id:
                if target[1] > int(work.year):
                    future_citations += 1
                else:
                    rows.append(("citation", work.topic_id, target[0], int(work.year)))
    if not rows:
        pairs = pd.DataFrame(columns=PAIR_COLUMNS)
    else:
        pairs = pd.DataFrame(rows, columns=PAIR_COLUMNS[:-1])
        pairs = (pairs.groupby(PAIR_COLUMNS[:-1]).size().rename("works").reset_index()
                 .sort_values(PAIR_COLUMNS[:-1]).reset_index(drop=True))
    pairs.attrs["future_citations_excluded"] = future_citations
    return pairs


def sampled_pair_counts(works: pd.DataFrame, samples: int = 20, seed: int = 0) -> pd.DataFrame:
    """Retain whole works with probability 1/2; citation endpoints must both survive.

    The SHA-256 rule matches the native Spark implementation and is independent of row order.
    Zero-edge samples are represented by the explicit sample count passed to stability.
    """
    frames = []
    for sample in range(samples):
        keep = works.work_id.map(lambda w, sample=sample: sha256(f"{seed}:{sample}:{w}".encode()).digest()[-1] % 2 == 0)
        pairs = pair_counts(works.loc[keep])
        pairs = pairs.groupby(["layer", "source", "target"], as_index=False).works.sum()
        frames.append(pairs.assign(year=0, sample_id=sample))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=[*PAIR_COLUMNS, "sample_id"])


def edges(pairs: pd.DataFrame, layer: str, max_year: int | None = None, directed: bool = False) -> pd.DataFrame:
    """Sum annual pair counts up to ``max_year``. Undirected output merges both directions."""
    if layer not in LAYERS:
        raise ValueError(f"Unknown layer: {layer}")
    selected = pairs[pairs.layer == layer]
    if max_year is not None:
        selected = selected[selected.year <= max_year]
    selected = selected[["source", "target", "works"]].copy()
    if not directed:
        swap = selected.source > selected.target
        selected.loc[swap, ["source", "target"]] = selected.loc[swap, ["target", "source"]].to_numpy()
    result = selected.groupby(["source", "target"], as_index=False).works.sum()
    return result.rename(columns={"works": "weight"}).sort_values(["source", "target"]).reset_index(drop=True)


CONSENSUS_RUNS = 30


def _louvain(graph: nx.Graph, seed: int) -> list[set]:
    return nx.community.louvain_communities(graph, weight="weight", seed=seed)


def _communities(graph: nx.Graph, runs: int = CONSENSUS_RUNS) -> dict[str, int]:
    """Consensus Louvain communities.

    A single Louvain run depends on its random seed.
    Following Lancichinetti & Fortunato (2012), Louvain runs with ``runs`` seeds, topics are linked by the share of
    runs that put them together, links below one half are dropped, and Louvain on that consensus graph gives the
    final, seed-robust grouping.
    """
    if graph.number_of_edges() == 0:
        groups = [{node} for node in sorted(graph)]
    else:
        together: dict[tuple[str, str], int] = {}
        for seed in range(runs):
            for group in _louvain(graph, seed):
                members = sorted(group)
                for i, a in enumerate(members):
                    for b in members[i + 1:]:
                        together[a, b] = together.get((a, b), 0) + 1
        consensus = nx.Graph()
        consensus.add_nodes_from(graph)
        consensus.add_weighted_edges_from((a, b, n / runs) for (a, b), n in together.items() if n / runs >= 0.5)
        groups = _louvain(consensus, 0) if consensus.number_of_edges() else [{node} for node in sorted(graph)]
    # Number communities by size, then by smallest member, so labels are stable across runs.
    ordered = sorted(groups, key=lambda group: (-len(group), min(group)))
    return {node: index + 1 for index, group in enumerate(ordered) for node in group}


def community_stability(pairs: pd.DataFrame, scope: Iterable[str], layer: str, communities: pd.Series,
                        samples: int = 20, *, sampled_pairs: pd.DataFrame | None = None) -> pd.DataFrame:
    """Compare communities with whole-work resamples. Aggregated edges alone cannot support this check."""
    scope = sorted(set(scope))
    original = communities.reindex(scope)
    kept = {topic: [] for topic in scope}
    scores = []
    for sample in range(samples) if sampled_pairs is not None else ():
        thinned = edges(sampled_pairs[sampled_pairs.sample_id == sample], layer)
        thinned = thinned[thinned.source.isin(scope) & thinned.target.isin(scope)]
        graph = nx.Graph()
        graph.add_nodes_from(scope)
        graph.add_weighted_edges_from(thinned[thinned.weight > 0].itertuples(index=False, name=None))
        found = pd.Series(_communities(graph)).reindex(scope)
        scores.append(_ari(original, found))
        for topic in scope:
            mates = original.index[(original == original[topic]) & (original.index != topic)]
            if len(mates):
                kept[topic].append(float((found[mates] == found[topic]).mean()))
    return pd.DataFrame({"topic_id": scope,
                         "stability": [float(np.mean(kept[t])) if kept[t] else np.nan for t in scope],
                         "ari": float(np.mean(scores)) if scores else np.nan,
                         "stability_method": "work_resampling" if sampled_pairs is not None else "not_computed"})


def _ari(a: pd.Series, b: pd.Series) -> float:
    table = pd.crosstab(a, b).to_numpy()

    def pairs_of(values):
        return float(sum(v * (v - 1) / 2 for v in np.asarray(values).ravel()))

    total = pairs_of([table.sum()])
    rows, columns = pairs_of(table.sum(axis=1)), pairs_of(table.sum(axis=0))
    expected = rows * columns / total if total else 0.0
    best = (rows + columns) / 2
    return float((pairs_of(table) - expected) / (best - expected)) if best != expected else 1.0


def node_metrics(pairs: pd.DataFrame, scope: Iterable[str], layer: str,
                 max_year: int | None = None) -> pd.DataFrame:
    """Structural position of every in-scope topic in one network layer.

    * ``strength``: total link weight (depends on corpus volume; descriptive only).
    * ``external_share``: share of link weight that goes to topics outside the selected field
      (co-assignment only; citation links never leave the field-scoped corpus).
    * ``community``: Louvain community within the selected field (seed fixed).
    * ``participation``: 1 - sum over communities of (weight to that community / weight)^2,
      using in-field links. 0 means all links stay in one community; values near 1 mean
      links spread over many communities, i.e. a topic at community boundaries.
    * ``betweenness``: weighted betweenness within the selected field (distance = 1 / weight).
    """
    scope = sorted(set(scope))
    inside = set(scope)
    links = edges(pairs, layer, max_year)
    full = nx.Graph()
    full.add_nodes_from(scope)
    full.add_weighted_edges_from(links.itertuples(index=False, name=None))
    field = full.subgraph(scope).copy()
    community = _communities(field)
    for _, _, data in field.edges(data=True):
        data["distance"] = 1 / data["weight"]
    betweenness = nx.betweenness_centrality(field, weight="distance", normalized=True) if len(field) > 2 else {}
    rows = []
    for topic in scope:
        weights = {neighbour: data["weight"] for neighbour, data in full[topic].items()}
        strength = float(sum(weights.values()))
        external = float(sum(w for n, w in weights.items() if n not in inside))
        internal = {n: w for n, w in weights.items() if n in inside}
        internal_total = sum(internal.values())
        by_community: dict[int, float] = {}
        for neighbour, weight in internal.items():
            by_community[community[neighbour]] = by_community.get(community[neighbour], 0.0) + weight
        participation = (1 - sum((w / internal_total) ** 2 for w in by_community.values())
                         if internal_total else np.nan)
        rows.append({"topic_id": topic, "layer": layer, "max_year": max_year, "degree": len(weights),
                     "field_degree": len(internal), "strength": strength,
                     # Citation links only connect works inside the field-scoped corpus.
                     "external_share": external / strength if strength and layer == "co_assignment" else np.nan,
                     "participation": participation, "betweenness": float(betweenness.get(topic, 0.0)),
                     "community": community[topic]})
    return pd.DataFrame(rows)


def _partial(r_xy: float, r_xz: float, r_yz: float) -> float:
    if not np.isfinite([r_xy, r_xz, r_yz]).all():
        return np.nan
    denominator = np.sqrt(max(0, (1 - r_xz ** 2) * (1 - r_yz ** 2)))
    return float((r_xy - r_xz * r_yz) / denominator) if denominator > 1e-12 else np.nan


def network_evaluation(pairs: pd.DataFrame, panel: pd.DataFrame, config: ProjectConfig,
                       scope: Iterable[str] | None = None, history: list | None = None) -> pd.DataFrame:
    """Do topics at community or field boundaries gain share afterwards?

    For each historical cutoff, the network uses works published up to the cutoff. The
    outcome and topic eligibility are the same as in the indicator evaluation. Rank
    correlations are reported with the outcome and with publication growth, plus the
    partial rank correlation with the outcome after accounting for growth. These are
    descriptive associations within one field, not significance tests.

    When ``history`` is a list, the per-topic rows behind each correlation are appended to it.
    """
    scope = sorted(set(scope) if scope is not None else set(panel.topic_id))
    rows = []
    for cutoff in config.evaluation_cutoffs:
        features = indicators(panel, config, cutoff).set_index("topic_id")
        outcome = share_outcome(panel, cutoff, config.outcome_horizon)
        eligible = features[features.eligible].join(outcome.rename("outcome"))
        for layer in LAYERS:
            metrics = node_metrics(pairs, scope, layer, cutoff).set_index("topic_id")
            joined = eligible.join(metrics[list(EVALUATED_METRICS)], how="inner")
            if history is not None:
                history.append(joined[["growth", "outcome", *EVALUATED_METRICS]].reset_index()
                               .assign(cutoff=cutoff, layer=layer))
            for metric in EVALUATED_METRICS:
                if metric == "external_share" and layer == "citation":
                    continue
                data = joined[[metric, "outcome", "growth"]].dropna()
                usable = len(data) >= 5 and data[metric].nunique() > 1 and data.outcome.nunique() > 1
                if usable:
                    ranks = data.rank()
                    r_outcome = float(ranks[metric].corr(ranks.outcome))
                    r_growth = float(ranks[metric].corr(ranks.growth))
                    r_growth_outcome = float(ranks.growth.corr(ranks.outcome))
                    partial = _partial(r_outcome, r_growth, r_growth_outcome)
                else:
                    r_outcome = r_growth = partial = np.nan
                rows.append({"cutoff": cutoff, "layer": layer, "metric": metric, "topics": len(data),
                             "spearman_outcome": r_outcome, "spearman_growth": r_growth,
                             "partial_given_growth": partial,
                             "partial_status": "ok" if np.isfinite(partial) else "unavailable",
                             "linked_topics": int((metrics.field_degree > 0).sum()),
                             "status": "ok" if usable else "insufficient_links"})
    return pd.DataFrame(rows)


def network_outputs(pairs: pd.DataFrame, names: pd.DataFrame, panel: pd.DataFrame,
                    config: ProjectConfig, *, sampled_pairs: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    """Gold tables for the explorer: annual pairs, full-period node metrics, and evaluation."""
    scope = sorted(panel.topic_id.unique())
    frames = []
    for layer in LAYERS:
        layer_nodes = node_metrics(pairs, scope, layer)
        stability = community_stability(pairs, scope, layer, layer_nodes.set_index("topic_id").community,
                                        sampled_pairs=sampled_pairs)
        frames.append(layer_nodes.merge(stability.rename(columns={"stability": "community_stability",
                                                                  "ari": "community_ari"}), on="topic_id"))
    nodes = pd.concat(frames, ignore_index=True)
    nodes["max_year"] = config.end_year
    in_scope = pd.Index(scope)
    topic_names = names.drop_duplicates("topic_id").set_index("topic_id")
    labelled = pairs.copy()
    for side in ("source", "target"):
        labelled[f"{side}_in_scope"] = labelled[side].isin(in_scope)
        labelled[f"{side}_name"] = labelled[side].map(topic_names.topic_name).fillna(labelled[side])
    history: list[pd.DataFrame] = []
    evaluation = network_evaluation(pairs, panel, config, scope, history)
    columns = ["cutoff", "layer", "topic_id", "growth", "outcome", *EVALUATED_METRICS]
    history_frame = pd.concat(history, ignore_index=True)[columns] if history else pd.DataFrame(columns=columns)
    return {"gold_topic_pairs": labelled, "gold_network_nodes": nodes, "gold_network_evaluation": evaluation,
            "gold_network_history": history_frame}
