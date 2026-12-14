"""The four questions, stated once.

Each question names the rows it counts and the split it uses. The HyperDX
chart and the Grafana panel are renderings of the same question, so a change
to a filter lands in both or in neither.

HyperDX searches events with a Lucene filter and aggregates in the product.
Grafana has no event search, so the same filter becomes a ClickHouse WHERE
against the OTel table the ClickStack collector writes. The SQL is the
Grafana rendering, not a second definition.
"""

from src.contract import (
    BODY,
    DURATION_NS,
    ERROR_SEVERITIES,
    ERROR_STATUS,
    LOGS,
    SEVERITY,
    SERVICE,
    SPAN,
    STATUS,
    TRACES,
    resource,
)


def _severity_in():
    quoted = ", ".join(f"'{level}'" for level in ERROR_SEVERITIES)
    return f"{SEVERITY} IN ({quoted})"


# Questions in display order. `split` is the group-by. `where` is everything
# beyond the service filter, which both renderers add themselves.
QUESTIONS = (
    {
        "id": "health",
        "title": "Is it up",
        "source": "events",
        "table": TRACES,
        "agg": "count",
        "field": None,
        "where": "",
        "split": SPAN,
        "note": "Span count by operation. A gap is the outage.",
    },
    {
        "id": "errors",
        "title": "What is failing",
        "source": "events",
        "table": LOGS,
        "agg": "count",
        "field": None,
        "where": _severity_in(),
        "split": BODY,
        "note": "Error and fatal log lines, grouped by the line.",
    },
    {
        "id": "latency",
        "title": "What is slow",
        "source": "events",
        "table": TRACES,
        "agg": "p99",
        "field": DURATION_NS,
        "where": "",
        "split": SPAN,
        "note": "p99 span duration in nanoseconds, by operation. Read from otel_traces, where Duration and SpanName are columns. The histogram table stores buckets, not one row per span, so it cannot answer this split.",
    },
    {
        "id": "changed",
        "title": "What changed",
        "source": "events",
        "table": TRACES,
        "agg": "count",
        "field": None,
        "where": f"{STATUS} = '{ERROR_STATUS}'",
        "split": resource("service.version"),
        "note": "Error spans by deployed version. A new version that owns the errors is the change.",
    },
)


def service_where(service):
    """The row filter both UIs share, as a ClickHouse predicate."""
    return f"{resource(SERVICE)} = '{service}'"


def full_where(question, service):
    """Service filter plus the question's own predicate, for Grafana SQL."""
    parts = [service_where(service)]
    if question["where"]:
        parts.append(question["where"])
    return " AND ".join(parts)


def select_sql(question, service):
    """One ClickHouse query that answers the question for Grafana.

    The time filter is Grafana's `$__timeFilter` on the OTel timestamp, so
    the panel follows the dashboard's range instead of baking one in.
    """
    timestamp = "Timestamp"
    where = full_where(question, service)
    split = question["split"]
    if question["agg"] == "count":
        value = "count()"
    elif question["agg"] == "p99":
        value = f"quantile(0.99)({question['field']})"
    else:
        raise ValueError(f"unknown agg: {question['agg']}")
    return (
        f"SELECT toStartOfMinute({timestamp}) AS time, {split} AS series, {value} AS value\n"
        f"FROM {question['table']}\n"
        f"WHERE {where}\n"
        f"  AND $__timeFilter({timestamp})\n"
        f"GROUP BY time, series\n"
        f"ORDER BY time"
    )
