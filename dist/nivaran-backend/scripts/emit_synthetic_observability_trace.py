"""Emit a synthetic, sanitized observability trace."""

from __future__ import annotations

import json
import os

from app.observability.local import trace


def main() -> int:
    exported = trace(
        "observability_smoke_test",
        {
            "component": "observability",
            "scenario": "synthetic_export_smoke_test",
            "synthetic": True,
            "status_after": "emitted",
        },
        public_trace=True,
    )

    result = {
        "status": "EXPORTED" if exported else "LOCAL_ONLY",
        "public_url": None,
        "public_sharing_requested": (
            exported and os.getenv("LANGFUSE_TRACE_PUBLIC", "0").strip() == "1"
        ),
        "langfuse_configured": bool(
            os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")
        ),
        "synthetic": True,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
