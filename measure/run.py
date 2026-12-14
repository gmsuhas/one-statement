"""Run the Grafana SQL for `checkout` against clickhouse local.

The dashboard SQL uses Grafana's `$__timeFilter` macro, which a ClickHouse
server cannot parse. This script strips that one line and runs the rest, so
what is checked is the filter, the table, and the aggregation. The macro
itself is not checked here.

    python3 measure/run.py

Writes results/measured.json. CLICKHOUSE overrides the binary location.
"""

import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).resolve().parent / "fixture.sql"
RESULTS = ROOT / "results" / "measured.json"
SERVICE = "checkout"

# What the fixture must produce. A query that drops the service filter counts
# the `other` rows and fails these numbers.
EXPECTED = {
    "Is it up": {"getCart": 1, "placeOrder": 3},
    "What is failing": {"timeout talking to payments": 2, "disk full": 1},
    "What is slow": {"getCart": 20000000, "placeOrder": 892000000},
    "What changed": {"1.3.0": 2},
}


def clickhouse_sql(raw):
    """Drop the Grafana time macro. The fixture rows are all `now()`."""
    kept = []
    for line in raw.splitlines():
        if "$__timeFilter" in line:
            continue
        kept.append(line)
    sql = "\n".join(kept)
    # The macro line was the second predicate, so the WHERE still stands.
    sql = sql.replace("WHERE ", "WHERE ")
    return sql + "\nFORMAT TabSeparated"


def statements(sql_text):
    """Split a script on semicolons, dropping comments and blanks."""
    cleaned = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        cleaned.append(line)
    parts = "\n".join(cleaned).split(";")
    return [p.strip() for p in parts if p.strip()]


def query_local(binary, sql, data):
    # A fresh directory each run. clickhouse local keeps tables on disk, so a
    # second run otherwise dies on "table already exists".
    return subprocess.run(
        [binary, "local", "--path", str(data), "--multiquery", "--query", sql],
        check=True,
        capture_output=True,
        text=True,
    )


def run(binary):
    import tempfile
    sys.path.insert(0, str(ROOT))
    from src.grafana import dashboard
    board = dashboard(SERVICE)
    setup = ";\n".join(statements(FIXTURE.read_text()))
    measured = {}
    for panel in board["panels"]:
        statement = clickhouse_sql(panel["targets"][0]["rawSql"]).replace(
            "\nFORMAT TabSeparated", ""
        )
        # One session: create the tables, load the rows, run the panel.
        query = setup + ";\n" + statement + "\nFORMAT TabSeparated"
        with tempfile.TemporaryDirectory() as data:
            out = query_local(binary, query, data)
        rows = {}
        for line in out.stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split("\t")
            series, value = parts[1], int(float(parts[2]))
            rows[series] = rows.get(series, 0) + value
        measured[panel["title"]] = dict(sorted(rows.items()))
    return measured


def main():
    binary = os.environ.get("CLICKHOUSE", "clickhouse")
    version = subprocess.run(
        [binary, "local", "--query", "SELECT version()"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    measured = run(binary)
    mismatches = {
        title: {"got": got, "expected": EXPECTED[title]}
        for title, got in measured.items()
        if got != EXPECTED[title]
    }
    payload = {
        "clickhouse": version,
        "service": SERVICE,
        "measured": measured,
        "expected": {title: dict(sorted(rows.items())) for title, rows in EXPECTED.items()},
        "match": not mismatches,
    }
    RESULTS.parent.mkdir(exist_ok=True)
    RESULTS.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))
    return 0 if payload["match"] else 1


if __name__ == "__main__":
    sys.exit(main())
