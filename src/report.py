"""Write both dashboards for one service.

    python3 src/report.py checkout

writes results/checkout.hyperdx.json and results/checkout.grafana.json.
The default service is `checkout`, which is a name, not a real system.
"""

import json
import sys
from pathlib import Path

from src.board import build

DEFAULT_SERVICE = "checkout"
RESULTS = Path(__file__).resolve().parent.parent / "results"


def main(argv):
    service = argv[1] if len(argv) > 1 else DEFAULT_SERVICE
    built = build(service)
    RESULTS.mkdir(exist_ok=True)
    written = []
    for kind in ("hyperdx", "grafana"):
        path = RESULTS / f"{service}.{kind}.json"
        path.write_text(json.dumps(built[kind], indent=2) + "\n")
        written.append(path.name)
    print(f"{service}: {', '.join(written)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
