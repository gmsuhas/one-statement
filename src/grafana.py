"""Grafana rendering of the same four questions.

Each question becomes one panel whose raw SQL is `select_sql`. The target is
a Grafana dashboard JSON import (schemaVersion 39, the shape the current
ClickHouse plugin expects) against a datasource named `clickhouse`. The
plugin's query type is `sql` with the editor left on the raw query, so what
runs is the SQL and nothing the visual builder adds.

This writes the JSON. It does not call Grafana.
"""

from src.contract import require
from src.questions import QUESTIONS, select_sql

DATASOURCE = "clickhouse"
SCHEMA_VERSION = 39


def _panel(question, service, index):
    return {
        "id": index + 1,
        "type": "timeseries",
        "title": question["title"],
        "description": question["note"],
        "gridPos": {"h": 8, "w": 12, "x": (index % 2) * 12, "y": (index // 2) * 8},
        "datasource": {"type": "grafana-clickhouse-datasource", "uid": DATASOURCE},
        "targets": [
            {
                "refId": "A",
                "datasource": {"type": "grafana-clickhouse-datasource", "uid": DATASOURCE},
                "editorType": "sql",
                "queryType": "timeseries",
                "rawSql": select_sql(question, service),
                "format": 2,
            }
        ],
    }


def dashboard(service):
    """One Grafana dashboard, four panels, one SQL each, one service."""
    service = require(service)
    return {
        "uid": f"one-statement-{service}",
        "title": service,
        "tags": ["one-statement", service],
        "schemaVersion": SCHEMA_VERSION,
        "timezone": "utc",
        "time": {"from": "now-1h", "to": "now"},
        "editable": False,
        "panels": [_panel(q, service, i) for i, q in enumerate(QUESTIONS)],
    }


def check(board):
    """Reject a board that is not one SQL panel per question.

    The panel title is the question, and the SQL must name the service and
    the table that question reads. A panel with no SQL, or SQL for a
    different table, is a board that drifted.
    """
    if board.get("schemaVersion") != SCHEMA_VERSION:
        raise ValueError("unexpected schemaVersion")
    titles = [p["title"] for p in board["panels"]]
    if titles != [q["title"] for q in QUESTIONS]:
        raise ValueError("panels are not the four questions, in order")
    for panel, question in zip(board["panels"], QUESTIONS):
        sql = panel["targets"][0]["rawSql"]
        if f"FROM {question['table']}" not in sql:
            raise ValueError(f"{question['id']} queries the wrong table")
        if question["where"] and question["where"] not in sql:
            raise ValueError(f"{question['id']} dropped its filter")
        if "ResourceAttributes['service.name']" not in sql:
            raise ValueError(f"{question['id']} does not filter on the service")
    return board
