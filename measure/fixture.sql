-- Rows the four questions are checked against.
-- Two services, so a query that drops the service filter fails by counting `other`.
-- Run by measure/run.py. Not a schema migration.

CREATE TABLE otel_logs (
    Timestamp DateTime64(9),
    Body String,
    SeverityText LowCardinality(String),
    ResourceAttributes Map(LowCardinality(String), String)
) ENGINE = Memory;

CREATE TABLE otel_traces (
    Timestamp DateTime64(9),
    SpanName LowCardinality(String),
    Duration UInt64,
    StatusCode LowCardinality(String),
    ResourceAttributes Map(LowCardinality(String), String)
) ENGINE = Memory;

INSERT INTO otel_logs VALUES
    (now(), 'timeout talking to payments', 'ERROR', map('service.name', 'checkout', 'service.version', '1.2.0', 'deployment.environment.name', 'prod')),
    (now(), 'timeout talking to payments', 'ERROR', map('service.name', 'checkout', 'service.version', '1.2.0', 'deployment.environment.name', 'prod')),
    (now(), 'disk full', 'FATAL', map('service.name', 'checkout', 'service.version', '1.2.0', 'deployment.environment.name', 'prod')),
    (now(), 'ok', 'INFO', map('service.name', 'checkout', 'service.version', '1.2.0', 'deployment.environment.name', 'prod')),
    (now(), 'timeout talking to payments', 'ERROR', map('service.name', 'other', 'service.version', '9', 'deployment.environment.name', 'prod'));

INSERT INTO otel_traces VALUES
    (now(), 'placeOrder', 100000000, 'STATUS_CODE_OK', map('service.name', 'checkout', 'service.version', '1.2.0', 'deployment.environment.name', 'prod')),
    (now(), 'placeOrder', 500000000, 'STATUS_CODE_ERROR', map('service.name', 'checkout', 'service.version', '1.3.0', 'deployment.environment.name', 'prod')),
    (now(), 'placeOrder', 900000000, 'STATUS_CODE_ERROR', map('service.name', 'checkout', 'service.version', '1.3.0', 'deployment.environment.name', 'prod')),
    (now(), 'getCart', 20000000, 'STATUS_CODE_OK', map('service.name', 'checkout', 'service.version', '1.2.0', 'deployment.environment.name', 'prod')),
    (now(), 'placeOrder', 100, 'STATUS_CODE_ERROR', map('service.name', 'other', 'service.version', '1.3.0', 'deployment.environment.name', 'prod'));
