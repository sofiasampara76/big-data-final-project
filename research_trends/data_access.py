from __future__ import annotations

import json
import time

import pandas as pd

from research_trends.config import GRAPH_TABLES, TABLE_PREFIX, identifier


class QueryError(RuntimeError):
    pass


class MissingTableError(QueryError):
    pass


def validate_table(frame, dataset, expected=None):
    if "dataset_id" not in frame or (frame.dataset_id != dataset).any():
        raise QueryError("The returned table does not belong to the selected dataset")
    if expected:
        columns = expected["columns"]
        if len(frame) != expected["rows"] or not set(columns) <= set(frame):
            raise QueryError("The table does not match its published schema or row count")
        from research_trends.analysis import analytic_fingerprint

        if analytic_fingerprint({expected["name"]: frame[columns]}) != expected["fingerprint"]:
            raise QueryError("The table does not match its published analytical fingerprint")
    return frame


def optional_tables(reader, names, dataset, expected=None):
    try:
        return {name: reader.read(name, dataset, expected[name]) if expected and name in expected
                else reader.read(name, dataset) for name in names}
    except MissingTableError:
        if expected and any(name in expected for name in names):
            raise QueryError("A required published network table is missing") from None
        return None

READABLE_TABLES = {"dataset_releases", "dim_topics", "gold_topic_year", "gold_indicators", "gold_evaluation", "gold_reconciliation",
                  "gold_topic_pairs", "gold_network_nodes", "gold_network_evaluation",
                  "gold_network_history"}


class WarehouseReader:
    def __init__(self, warehouse_id: str, catalog: str, schema: str, client=None):
        from databricks.sdk import WorkspaceClient

        if not warehouse_id:
            raise ValueError("DATABRICKS_WAREHOUSE_ID is required")
        self.client = client or WorkspaceClient()
        self.warehouse_id = warehouse_id
        self.namespace = f"{identifier(catalog)}.{identifier(schema)}"

    def query(self, statement: str, params: dict | None = None) -> pd.DataFrame:
        from databricks.sdk.service.sql import StatementParameterListItem

        response = self.client.statement_execution.execute_statement(
            warehouse_id=self.warehouse_id, statement=statement, wait_timeout="30s",
            parameters=[StatementParameterListItem(name=k, value=str(v), type="STRING") for k, v in (params or {}).items()],
        )
        for _ in range(45):
            state = str(getattr(response.status.state, "value", response.status.state))
            if state == "SUCCEEDED":
                break
            if state in {"FAILED", "CANCELED", "CLOSED"}:
                error = response.status.error
                if error and "TABLE_OR_VIEW_NOT_FOUND" in str(error.message):
                    raise MissingTableError("The requested analytical table is absent")
                raise QueryError("The analytical query failed. Check warehouse availability and app permissions.")
            time.sleep(2)
            response = self.client.statement_execution.get_statement(response.statement_id)
        else:
            self.client.statement_execution.cancel_execution(response.statement_id)
            raise TimeoutError("The SQL warehouse is taking too long to respond. Retry after it starts.")
        columns = response.manifest.schema.columns if response.manifest and response.manifest.schema else []
        result = response.result
        data = list(result.data_array or []) if result else []
        next_index = result.next_chunk_index if result else None
        while next_index is not None:
            chunk = self.client.statement_execution.get_statement_result_chunk_n(response.statement_id, next_index)
            data.extend(chunk.data_array or [])
            next_index = chunk.next_chunk_index
        frame = pd.DataFrame(data, columns=[c.name for c in columns])
        for column in columns:
            kind = (column.type_text or "").upper()
            if kind.startswith(("BIGINT", "INT", "SMALLINT", "DOUBLE", "FLOAT", "DECIMAL")):
                frame[column.name] = pd.to_numeric(frame[column.name], errors="coerce")
            elif kind == "BOOLEAN":
                frame[column.name] = frame[column.name].map(lambda x: x is True or str(x).lower() == "true")
        return frame

    def release(self):
        result = self.query(f"SELECT * FROM {self.namespace}.{TABLE_PREFIX}dataset_releases ORDER BY published_at DESC, dataset_id DESC LIMIT 1")
        if result.empty:
            raise LookupError("No validated dataset has been published yet. Run the pipeline first.")
        row = result.iloc[0]
        manifest = json.loads(row.manifest_json)
        if manifest["dataset_id"] != row.dataset_id or manifest["fingerprint"] != row.fingerprint:
            raise QueryError("The release manifest disagrees with its registry entry")
        if not manifest.get("validation", {}).get("passed"):
            raise QueryError("The selected release has no passing validation record")
        return manifest

    def read(self, name: str, dataset: str, expected=None) -> pd.DataFrame:
        if name not in READABLE_TABLES or name == "dataset_releases":
            raise ValueError("Table is outside the explorer's read contract")
        read_name = "app_" + name if name in GRAPH_TABLES else name
        frame = self.query(f"SELECT * FROM {self.namespace}.{identifier(TABLE_PREFIX + read_name)} WHERE dataset_id = :dataset_id",
                           {"dataset_id": dataset})
        return validate_table(frame, dataset, expected)

    def examples(self, topic: str, dataset: str) -> pd.DataFrame:
        return self.query(f"SELECT work_id, title, year, doi FROM {self.namespace}.{TABLE_PREFIX}silver_works "
                          "WHERE dataset_id = :dataset_id AND topic_id = :topic_id "
                          "ORDER BY year DESC, work_id LIMIT 25", {"dataset_id": dataset, "topic_id": topic})
