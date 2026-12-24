"""Emit a synthetic, sanitized observability trace."""

from __future__ import annotations

import argparse, os, json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.observability.local import trace, trace_context, readback


def main() -> int:
    result = {"synthetic": True, "public_sharing_requested": False}
    parser = argparse.ArgumentParser()
    parser.add_argument("--read-only", nargs="+")
    parser.add_argument("--expected",type=json.loads)
    args = parser.parse_args()
    if args.read_only:
        from langfuse import Langfuse
        client = Langfuse()
        result.update(authenticated=bool(client.auth_check()), queued=False, traces={})
        if result["authenticated"]:
            for tid in args.read_only:
                receipt = readback(client,tid,args.expected or {},int(os.getenv("NIVARAN_READ_POLLS","6")))
                if args.expected:
                    result.update(receipt,trace_id=tid,observations=args.expected,verification="read_only")
                result["traces"][tid] = receipt
        print(json.dumps(result))
        return 0 if result["authenticated"] and all(
            r["independently_verified"] for r in result["traces"].values()) else 2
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
