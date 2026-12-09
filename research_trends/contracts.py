"""SQL compatibility views for the team's documented interfaces."""
from research_trends.config import GRAPH_TABLES, TABLE_PREFIX, identifier


def app_graph_views(namespace: str) -> dict[str, str]:
    """Owner-rights views avoid requiring MANAGE on a teammate's shared tables.

    All published IDs remain queryable, so an app pinned to an older release stays consistent.
    """
    registry = f"{namespace}.{identifier(TABLE_PREFIX + 'dataset_releases')}"
    return {"app_" + name: f"SELECT t.* FROM {namespace}.{identifier(TABLE_PREFIX + name)} t "
            f"JOIN {registry} r ON t.dataset_id = r.dataset_id" for name in GRAPH_TABLES}


def contract_views(namespace: str) -> dict[str, str]:
    def table(name):
        return f"{namespace}.{identifier(TABLE_PREFIX + name)}"

    latest = f"SELECT dataset_id FROM {table('dataset_releases')} ORDER BY published_at DESC, dataset_id DESC LIMIT 1"

    def current(name):
        return f"SELECT t.* FROM {table(name)} t JOIN ({latest}) r ON t.dataset_id = r.dataset_id"

    signals = current("gold_indicators")
    long_scores = " UNION ALL ".join(
        f"SELECT dataset_id, topic_id, cutoff AS cutoff_year, '{metric}' AS indicator, "
        f"CAST({metric} AS DOUBLE) AS value, eligible FROM ({signals})"
        for metric in ("growth", "relative_growth", "acceleration", "composite", "composite_candidate", "volume"))
    return {
        "works": f"SELECT dataset_id, work_id, year, TRY_CAST(publication_date AS DATE) AS publication_date, "
                 f"title, doi, type AS work_type, cited_by_count, author_ids, institution_ids, topic_id AS primary_topic_id "
                 f"FROM ({current('silver_works')})",
        "work_topics": f"SELECT DISTINCT dataset_id, work_id, assignment.* FROM "
                       f"(SELECT dataset_id, work_id, EXPLODE(topic_assignments) AS assignment FROM ({current('silver_works')})) "
                       "WHERE assignment.topic_id IS NOT NULL AND assignment.topic_id != ''",
        "citations": f"SELECT DISTINCT dataset_id, citing_id, cited_id FROM "
                     f"(SELECT dataset_id, work_id AS citing_id, EXPLODE(referenced_works) AS cited_id "
                     f"FROM ({current('silver_works')}))",
        "topic_year": f"SELECT dataset_id, topic_id, year, n AS n_works, "
                      f"CAST(n AS DOUBLE)/field_n AS share_in_field, "
                      "CAST(NULL AS BIGINT) AS n_authors, CAST(NULL AS BIGINT) AS n_institutions, "
                      f"'primary' AS counting_method FROM ({current('gold_topic_year')})",
        "topic_scores": "SELECT dataset_id, topic_id, cutoff_year, indicator, value, "
                        "CASE WHEN eligible AND value IS NOT NULL THEN ROW_NUMBER() OVER (PARTITION BY dataset_id, cutoff_year, indicator, eligible "
                        f"ORDER BY value DESC NULLS LAST, topic_id) END AS rank FROM ({long_scores})",
        "metadata_topic_year": current("gold_metadata_topic_year"),
    }
