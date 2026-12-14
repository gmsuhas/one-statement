# one-statement

One statement of four questions, written out as both dashboards.

**TLDR.** A team builds the board in Grafana, then someone rebuilds it in
ClickStack, and the two stop asking the same thing. one-statement states
the four questions once and writes both documents from that statement. The
HyperDX filter is a search, the Grafana filter is SQL, and they are two
spellings of one predicate. A service name that would change the filter is
rejected. Nothing here deploys either product.

Read this if two groups are each drawing "the service dashboard" and you
want them to start from the same questions. If you already have one UI and
people use it, you do not need it.

## The four questions

| | Question | Rows | Split |
| --- | --- | --- | --- |
| health | Is it up | `otel_traces` | operation |
| errors | What is failing | `otel_logs`, severity ERROR or FATAL | the log line |
| latency | What is slow | `otel_traces`, p99 of `Duration` | operation |
| changed | What changed | `otel_traces` with status `STATUS_CODE_ERROR` | `service.version` |

Every question is filtered to `service.name`. The attribute names are the
OpenTelemetry ones (`service.name`, `deployment.environment.name`,
`service.version`), read from the semantic conventions on 2026-12-13.

The two spellings of the predicate beyond that filter:

| Question | HyperDX search | ClickHouse SQL |
| --- | --- | --- |
| errors | `level:ERROR OR level:FATAL` | `SeverityText IN ('ERROR', 'FATAL')` |
| changed | `level:error` | `StatusCode = 'STATUS_CODE_ERROR'` |

HyperDX's search is `property:value`, case-insensitive, combined with AND
and OR. That is the search page, read on 2026-12-13, and it is the syntax
the dashboard `where` field takes. It is not SQL, so the SQL spelling never
goes in that field.

Latency reads `otel_traces`, not the histogram table. A histogram stores
buckets, so it has no `SpanName` column to split on. p99 of `Duration` on
the span table is the question both UIs can ask.

## The two documents

HyperDX takes a dashboard whose `query` is `service.name:checkout` and whose
charts are the four questions. The shape is the create-dashboard body at
`https://www.hyperdx.io/docs/api/dashboards`, read on 2026-12-13. Grafana
takes the same four questions as SQL against a ClickHouse datasource named
`clickhouse`, in a schemaVersion 39 dashboard. `$__timeFilter` is left in
the SQL for the Grafana plugin to fill.

```sh
python3 -m src.report checkout
```

writes `results/checkout.hyperdx.json` and `results/checkout.grafana.json`.
`src/board.py` refuses to write them if the titles, the order, or the
service filter disagree.

## Measured

`measure/run.py` loads twelve fixture rows (two services, so a dropped
filter counts the wrong one) and runs the Grafana SQL with the time macro
removed. Run against ClickHouse 26.12.1.2762 on 2026-12-13:

| Question | Series | Value |
| --- | --- | ---: |
| Is it up | getCart | 1 |
| Is it up | placeOrder | 3 |
| What is failing | disk full | 1 |
| What is failing | timeout talking to payments | 2 |
| What is slow | getCart | 20,000,000 |
| What is slow | placeOrder | 892,000,000 |
| What changed | 1.3.0 | 2 |

The `other` service contributes nothing. `results/measured.json` is that
run. The INFO log line is excluded, and the error spans sit on version
1.3.0, which is the change the last question is there to show.

```sh
python3 measure/run.py
```

It needs a ClickHouse binary. `CLICKHOUSE=/path/to/clickhouse` overrides the
default. The binary is used as `clickhouse local` and the tables are created
in a throwaway directory.

## Run

```sh
python3 -m unittest discover -s tests
python3 -m src.report checkout
```

Neither needs a ClickHouse binary.

## What this does not do

It does not import the JSON into HyperDX or Grafana, and it does not check
that a running HyperDX accepts the chart body. The search spelling is taken
from the docs and is not executed. The Grafana check runs the SQL in
`clickhouse local` after removing `$__timeFilter`, so the macro itself is
unchecked. It does not page anyone: an alarm is a different product from a
board. It assumes the ClickStack OTel table names (`otel_logs`,
`otel_traces`) and resource attributes stored in `ResourceAttributes`. A
collector that flattens those attributes to columns will not match this SQL.
