"""Emit a synthetic, sanitized observability trace."""

from __future__ import annotations

import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.observability.local import trace, trace_context


def main() -> int:
    result = {"synthetic": True, "public_sharing_requested": False}
    with trace_context() as correlation:
        result["trace_id"] = correlation
        trace(
            "observability_smoke_test",
            {"component": "observability", "scenario": "synthetic_export_smoke_test",
             "synthetic": True, "status_after": "emitted"},
            delivery=result,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["independently_verified"] else 1 if result["status"] == "FAILED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
