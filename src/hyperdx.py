"""HyperDX (ClickStack) rendering of the four questions.

The shape is the create-dashboard body documented at
https://www.hyperdx.io/docs/api/dashboards on 2026-12-13. POST /api/v1/dashboards
takes `name`, `query`, `tags`, and `charts`. A chart holds series that share
one type and one groupBy. `query` is the dashboard-wide filter, so the
service filter lives there once and every chart inherits it.

`where` on a series is a HyperDX search, not SQL. The search docs (read the
same day) take `property:value`, combined with AND and OR. A series gets the
question's `search` spelling.

This writes the JSON. It does not call the API.
"""

from src.contract import SERVICE, require
from src.questions import QUESTIONS

# 12-column grid, two charts per row, matching the docs' x/y/w/h placement.
CHART_W = 6
CHART_H = 8

SERIES_TYPES = {"time", "histogram", "search", "number", "table", "markdown"}
AGG_FNS = {
    "avg", "avg_rate", "count", "count_distinct", "max", "max_rate",
    "min", "min_rate", "p50", "p50_rate", "p90", "p90_rate", "p95",
    "p95_rate", "p99", "p99_rate", "sum", "sum_rate",
}
SOURCES = {"events", "metrics"}


def _series(question):
    series = {
        "type": "time",
        "dataSource": question["source"],
        "aggFn": question["agg"],
        "where": question["search"],
        "groupBy": [question["split"]],
    }
    if question["field"] is not None:
        series["field"] = question["field"]
    return series


def _chart(question, index):
    return {
        "id": question["id"],
        "name": question["title"],
        "x": (index % 2) * CHART_W,
        "y": (index // 2) * CHART_H,
        "w": CHART_W,
        "h": CHART_H,
        "asRatio": False,
        "series": [_series(question)],
    }


def dashboard(service):
    """One HyperDX dashboard whose global filter is this service."""
    service = require(service)
    charts = [_chart(q, i) for i, q in enumerate(QUESTIONS)]
    return {
        "name": service,
        "query": f"{SERVICE}:{service}",
        "tags": ["one-statement", service],
        "charts": charts,
    }


def check(board):
    """Reject a board the documented API would reject.

    Series inside one chart must share a type and a groupBy, and every agg
    and source must be one the API lists. A board that fails here is not
    imported, rather than imported and silently empty.
    """
    if not board.get("name") or not isinstance(board.get("query"), str):
        raise ValueError("dashboard needs a name and a query")
    seen = set()
    for chart in board["charts"]:
        if chart["id"] in seen:
            raise ValueError(f"duplicate chart id: {chart['id']}")
        seen.add(chart["id"])
        types = {s["type"] for s in chart["series"]}
        groups = {tuple(s["groupBy"]) for s in chart["series"]}
        if len(types) != 1 or len(groups) != 1:
            raise ValueError(f"chart {chart['id']} mixes series type or groupBy")
        for series in chart["series"]:
            if series["type"] not in SERIES_TYPES:
                raise ValueError(f"unknown series type: {series['type']}")
            if series["aggFn"] not in AGG_FNS:
                raise ValueError(f"unknown aggFn: {series['aggFn']}")
            if series["dataSource"] not in SOURCES:
                raise ValueError(f"unknown dataSource: {series['dataSource']}")
            if series["dataSource"] == "metrics" and "metricDataType" not in series:
                raise ValueError("a metric series needs metricDataType")
            if series["aggFn"] != "count" and "field" not in series:
                raise ValueError(f"{series['aggFn']} needs a field")
    if seen != {q["id"] for q in QUESTIONS}:
        raise ValueError("dashboard is missing a question")
    return board
