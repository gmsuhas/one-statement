"""The attributes a service must stamp on every signal.

Both UIs filter on these names. A board that filters on a different name is
a second board, which is the failure this tool exists to stop. The names are
the OpenTelemetry semantic conventions, not a private vocabulary.

Read from the OpenTelemetry semantic conventions on 2026-12-13:
https://opentelemetry.io/docs/specs/semconv/registry/attributes/service/
https://opentelemetry.io/docs/specs/semconv/registry/attributes/deployment/
"""

SERVICE = "service.name"
ENV = "deployment.environment.name"
VERSION = "service.version"

REQUIRED = (SERVICE, ENV, VERSION)

# ClickStack's OTel tables (the names the clickstack Helm chart wires as
# default sources) and the column each attribute lands in.
LOGS = "otel_logs"
TRACES = "otel_traces"

SEVERITY = "SeverityText"
BODY = "Body"
SPAN = "SpanName"
DURATION_NS = "Duration"
STATUS = "StatusCode"
TRACE_ID = "TraceId"

ERROR_SEVERITIES = ("ERROR", "FATAL")
ERROR_STATUS = "STATUS_CODE_ERROR"


def resource(attribute):
    """ClickHouse expression for a resource attribute on an OTel table.

    The ClickHouse exporter stores resource attributes as a Map. Both boards
    read the attribute from that map, so a rename on one side cannot drift.
    """
    if attribute not in REQUIRED:
        raise ValueError(f"unknown attribute: {attribute}")
    return f"ResourceAttributes['{attribute}']"


def require(service):
    """Reject a service name that cannot be a filter value.

    The name is interpolated into a filter and a SQL literal. Spaces, quotes,
    and glob characters would make the two UIs filter different rows.
    """
    if not isinstance(service, str) or not service:
        raise ValueError("service name is required")
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")
    if any(ch not in allowed for ch in service):
        raise ValueError(
            "service name may contain only letters, digits, hyphen, underscore, dot"
        )
    if service[0] in ".-" or service[-1] in ".-":
        raise ValueError("service name cannot start or end with a separator")
    return service
