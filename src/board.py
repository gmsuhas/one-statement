"""Build both dashboards for one service and refuse them if they disagree.

The two JSON documents answer the same four questions in the same order,
filtered to the same service. `agree` is the check that makes that true:
same titles, same tables, and the service name present on both sides.
Either rendering that fails its own schema check is rejected before the
comparison, so a broken document never counts as agreement.
"""

from src.contract import SERVICE, require
from src.grafana import check as check_grafana
from src.grafana import dashboard as grafana_dashboard
from src.hyperdx import check as check_hyperdx
from src.hyperdx import dashboard as hyperdx_dashboard
from src.questions import QUESTIONS


def build(service):
    """Return both dashboards for `service`, already checked."""
    service = require(service)
    hyperdx = check_hyperdx(hyperdx_dashboard(service))
    grafana = check_grafana(grafana_dashboard(service))
    agree(hyperdx, grafana, service)
    return {"service": service, "hyperdx": hyperdx, "grafana": grafana}


def agree(hyperdx, grafana, service):
    """The two documents are the same board, or this raises.

    Compared: the question order, the table each question reads, and that
    the service filter is the global HyperDX query and inside every Grafana
    panel. The JSON shape is allowed to differ. The question is not.
    """
    service = require(service)
    expected = [q["title"] for q in QUESTIONS]
    hyperdx_titles = [c["name"] for c in hyperdx["charts"]]
    grafana_titles = [p["title"] for p in grafana["panels"]]
    if hyperdx_titles != expected or grafana_titles != expected:
        raise ValueError("the two dashboards do not ask the same questions")
    if hyperdx["query"] != f"{SERVICE}:{service}":
        raise ValueError("HyperDX filter is not the service")
    for chart, question in zip(hyperdx["charts"], QUESTIONS):
        if chart["id"] != question["id"]:
            raise ValueError("chart order drifted from the questions")
    for panel, question in zip(grafana["panels"], QUESTIONS):
        sql = panel["targets"][0]["rawSql"]
        if f"'{service}'" not in sql:
            raise ValueError(f"Grafana panel {question['id']} lost the service")
        if f"FROM {question['table']}" not in sql:
            raise ValueError(f"Grafana panel {question['id']} reads a different table")
    return True
