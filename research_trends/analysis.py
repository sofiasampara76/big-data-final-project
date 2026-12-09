from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from research_trends.config import ProjectConfig

METHODS = ("growth", "relative_growth", "acceleration", "composite", "volume")


def validate_panel(panel: pd.DataFrame, config: ProjectConfig) -> None:
    required = {"topic_id", "topic_name", "year", "n", "field_n"}
    if not required <= set(panel):
        raise ValueError(f"Missing panel columns: {sorted(required - set(panel))}")
    if panel.empty or panel.duplicated(["topic_id", "year"]).any():
        raise ValueError("Panel is empty or contains duplicate topic-year rows")
    if panel[list(required)].isna().any().any():
        raise ValueError("Panel contains missing required values")
    for column in ("year", "n", "field_n"):
        values = pd.to_numeric(panel[column], errors="raise")
        if not np.isfinite(values).all() or (values < 0).any() or (values % 1 != 0).any():
            raise ValueError(f"{column} must contain finite nonnegative integers")
    if set(panel.year) != set(config.years):
        raise ValueError("Panel year coverage is incomplete")
    for _, group in panel.groupby("topic_id"):
        if set(group.year) != set(config.years):
            raise ValueError("A topic has missing years; extraction gaps cannot become zeros")
    yearly = panel.groupby("year").agg(total=("n", "sum"), denominator=("field_n", "first"),
                                      denominator_values=("field_n", "nunique"))
    if (yearly.denominator_values != 1).any() or (yearly.total != yearly.denominator).any():
        raise ValueError("Primary-topic counts do not reconcile with the field denominator")
    if (yearly.denominator <= 0).any():
        raise ValueError("Field denominator must be positive in every year")


def _slope(values: np.ndarray) -> float:
    x = np.arange(len(values), dtype=float)
    return float(np.dot(x - x.mean(), values - values.mean()) / np.dot(x - x.mean(), x - x.mean()))


def indicators(panel: pd.DataFrame, config: ProjectConfig, cutoff: int,
               threshold: int | None = None) -> pd.DataFrame:
    validate_panel(panel, config)
    if cutoff not in config.years:
        raise ValueError("Cutoff lies outside the publication range")
    threshold = config.min_recent_count if threshold is None else threshold
    history = panel[panel.year <= cutoff]  # No future observations enter eligibility, features, or ranks.
    w = config.window
    rows = []
    for topic, group in history.groupby("topic_id", sort=True):
        group = group.sort_values("year")
        indexed = group.set_index("year")
        enough = cutoff - 2 * w + 1 >= config.start_year
        recent = indexed.loc[max(config.start_year, cutoff - w + 1):cutoff]
        volume = int(recent.n.sum())
        row = {"topic_id": topic, "topic_name": group.topic_name.iloc[-1], "cutoff": cutoff,
               "recent_count": volume, "volume": int(indexed.loc[cutoff, "n"]),
               "share": float(indexed.loc[cutoff, "n"] / indexed.loc[cutoff, "field_n"]),
               "threshold": threshold, "eligible": bool(enough and volume >= threshold),
               "reason": "" if enough and volume >= threshold else
                         ("Insufficient history" if not enough else f"Fewer than {threshold} recent publications"),
               "growth": np.nan, "relative_growth": np.nan, "acceleration": np.nan,
               "growth_variability": np.nan}
        if enough:
            previous = indexed.loc[cutoff - 2 * w + 1:cutoff - w]
            growth = np.log((recent.n.sum() + 1) / (previous.n.sum() + 1))
            field_growth = np.log(recent.field_n.sum() / previous.field_n.sum())
            row.update(growth=float(growth), relative_growth=float(growth - field_growth),
                       acceleration=_slope(np.log1p(recent.n.to_numpy(dtype=float))) -
                                    _slope(np.log1p(previous.n.to_numpy(dtype=float))),
                       growth_variability=float(np.std(np.diff(np.log1p(recent.n.to_numpy(dtype=float))))))
        rows.append(row)
    result = pd.DataFrame(rows)
    mask = result.eligible
    for metric in ("growth", "relative_growth", "acceleration"):
        result[f"{metric}_percentile"] = np.nan
        result.loc[mask, f"{metric}_percentile"] = result.loc[mask, metric].rank(pct=True, method="average") * 100
    result["composite"] = result[[f"{m}_percentile" for m in ("growth", "relative_growth", "acceleration")]].mean(axis=1)
    result["rank"] = pd.Series(pd.NA, index=result.index, dtype="Int64")
    ordered = result[mask].sort_values(["composite", "topic_id"], ascending=[False, True])
    result.loc[ordered.index, "rank"] = range(1, len(ordered) + 1)
    return result


def share_outcome(panel: pd.DataFrame, cutoff: int, horizon: int) -> pd.Series:
    """Log change in pooled field share: the next ``horizon`` years versus the last ``horizon`` observed."""
    recent = panel[panel.year.between(cutoff - horizon + 1, cutoff)].groupby("topic_id")[["n", "field_n"]].sum()
    future = panel[panel.year.between(cutoff + 1, cutoff + horizon)].groupby("topic_id")[["n", "field_n"]].sum()
    return np.log((future.n + 1) / future.field_n) - np.log((recent.n + 1) / recent.field_n)


def evaluate(panel: pd.DataFrame, config: ProjectConfig) -> pd.DataFrame:
    validate_panel(panel, config)
    rows = []
    for threshold in config.sensitivity_thresholds:
        for cutoff in config.evaluation_cutoffs:
            features = indicators(panel, config, cutoff, threshold)
            eligible = features[features.eligible].set_index("topic_id")
            target = share_outcome(panel, cutoff, config.outcome_horizon)
            eligible = eligible.join(target.rename("outcome"))
            for method in METHODS:
                ordered = eligible.reset_index().sort_values([method, "topic_id"], ascending=[False, True])
                k = min(config.top_k, len(ordered))
                truth = eligible.reset_index().sort_values(["outcome", "topic_id"], ascending=[False, True])
                overlap = len(set(ordered.head(k).topic_id) & set(truth.head(k).topic_id)) / k if k else np.nan
                rho = eligible[method].corr(eligible.outcome, method="spearman") if (
                    len(eligible) >= 3 and eligible[method].nunique() > 1 and eligible.outcome.nunique() > 1
                ) else np.nan
                rows.append({"cutoff": cutoff, "threshold": threshold, "method": method,
                             "eligible_topics": len(eligible), "k": k, "spearman": rho,
                             "top_k_overlap": overlap, "random_expected_overlap": k / len(eligible) if k else np.nan,
                             "holdout": cutoff == max(config.evaluation_cutoffs),
                             "status": "ok" if len(eligible) >= 3 else "insufficient_topics"})
    return pd.DataFrame(rows)


def all_indicators(panel: pd.DataFrame, config: ProjectConfig) -> pd.DataFrame:
    return pd.concat([indicators(panel, config, cutoff) for cutoff in config.years], ignore_index=True)


def latest_topic_summaries(signals: pd.DataFrame, limit: int = 10) -> dict[str, pd.DataFrame]:
    """Return latest eligible growth, decline, stability, and volatility rankings."""
    required = {
        "cutoff", "eligible", "topic_id", "topic_name", "recent_count",
        "growth", "relative_growth", "growth_variability", "share",
    }
    if not required.issubset(signals.columns):
        raise ValueError(f"Missing indicator columns: {sorted(required - set(signals.columns))}")
    if limit <= 0:
        raise ValueError("limit must be positive")
    if signals.empty:
        raise ValueError("signals must not be empty")

    latest = signals[signals.cutoff == signals.cutoff.max()]
    eligible = latest[latest.eligible].copy()
    sort_id = "topic_id"
    return {
        "growing": eligible.sort_values(
            ["relative_growth", sort_id], ascending=[False, True]
        ).head(limit),
        "declining": eligible[eligible.relative_growth < 0].sort_values(
            ["relative_growth", sort_id], ascending=[True, True]
        ).head(limit),
        "stable": eligible.sort_values(
            ["growth_variability", sort_id], ascending=[True, True]
        ).head(limit),
        "volatile": eligible.sort_values(
            ["growth_variability", sort_id], ascending=[False, True]
        ).head(limit),
    }


def analytic_fingerprint(frames: dict[str, pd.DataFrame]) -> str:
    digest = hashlib.sha256()
    for name, frame in sorted(frames.items()):
        clean = frame.reindex(sorted(frame.columns), axis=1).copy()
        clean = clean.sort_values(list(clean.columns), na_position="last").reset_index(drop=True)
        payload = json.loads(clean.to_json(orient="records", double_precision=12))
        digest.update(name.encode())
        digest.update(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
    return digest.hexdigest()
