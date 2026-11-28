"""M4/M3 — Typed, Nidhi-owned adapter to Samruddhi's REAL backend API.

This adapter calls the existing FastAPI routes in ``app.main`` through a
FastAPI ``TestClient`` against a temporary SQLite database. It does NOT invent
endpoints and does NOT create a second database. Every result is backed by a
real HTTP call and real persisted state; ``real_call`` is always True.

A caller can supply ``offline=True`` only for explicit no-backend dependency
tests; in that case ``real_call`` is False and the result is clearly labelled
as a test double. No result is ever presented as persisted unless it truly is.
"""
from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi.testclient import TestClient

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2].parent / "data"


@dataclass
class BackendResult:
    """Typed result of an authorized backend operation."""

    success: bool
    operation: str
    real_call: bool
    status: str = ""
    policy_rule: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None

    def safe_dict(self) -> Dict[str, Any]:
        """Return an audit-safe copy (no raw private text, no tokens)."""
        safe_payload = dict(self.payload)
        safe_payload.pop("citizen_token", None)
        safe_payload.pop("description_private", None)
        return {
            "success": self.success,
            "operation": self.operation,
            "real_call": self.real_call,
            "status": self.status,
            "policy_rule": self.policy_rule,
            "error": self.error,
            "payload_keys": sorted(safe_payload.keys()),
        }


class GrievanceBackendAdapter:
    """Calls the real FastAPI backend for submission, confirmation and tracking."""

    def __init__(self, *, data_dir: Optional[str] = None, offline: bool = False) -> None:
        self.offline = offline
        self._tmpdir: Optional[tempfile.TemporaryDirectory] = None
        self.client: Optional[TestClient] = None

        if offline:
            return

        data = data_dir or str(DEFAULT_DATA_DIR)
        # ignore_cleanup_errors: on Windows the SQLite file may stay briefly
        # locked after the TestClient closes; cleanup must never fail a real call.
        self._tmpdir = tempfile.TemporaryDirectory(
            prefix="nivaran-m3-", ignore_cleanup_errors=True
        )
        db_path = os.path.join(self._tmpdir.name, "m3.sqlite3")

        from app.main import create_app

        app = create_app(db_path=db_path, data_dir=data)
        self.client = TestClient(app)
        # Enter the context so the app lifespan runs init_db (creates tables).
        self.client.__enter__()

    def close(self) -> None:
        if self.client is not None:
            try:
                # Exit the context so the app lifespan shuts down cleanly.
                self.client.__exit__(None, None, None)
            except Exception:
                pass
            self.client = None
        if self._tmpdir is not None:
            self._tmpdir.cleanup()
            self._tmpdir = None

    # ------------------------------------------------------------------
    # Real operations
    # ------------------------------------------------------------------

    def submit_and_confirm(
        self,
        *,
        description: str,
        category_id: str,
        broad_location: str,
        correlation_key: str,
    ) -> BackendResult:
        """Create a server draft and confirm it via the REAL backend.

        Two real HTTP calls:
          1. POST /api/grievances  → draft + citizen_token
          2. POST /api/grievances/{gid}/confirm → policy gate + real persistence

        The backend's deterministic policy decides ASSIGNED vs HUMAN_REVIEW.
        Sensitive/identity-hidden categories are NEVER auto-closed and never get
        a work order at confirmation time.
        """
        if self.offline or self.client is None:
            return BackendResult(
                success=False,
                operation="submit_and_confirm",
                real_call=False,
                error="BACKEND_UNAVAILABLE_OFFLINE",
            )

        try:
            # 1. Create the server draft (real persisted row).
            draft_resp = self.client.post(
                "/api/grievances",
                json={
                    "description": description,
                    "category_id": category_id,
                    "broad_location": broad_location,
                },
            )
            if draft_resp.status_code != 201:
                return BackendResult(
                    success=False,
                    operation="submit_and_confirm",
                    real_call=True,
                    status="DRAFT_REJECTED",
                    error=f"HTTP_{draft_resp.status_code}: {draft_resp.text[:200]}",
                )

            draft = draft_resp.json()
            gid = draft["grievance_id"]
            token = draft["citizen_token"]

            # 2. Authenticated citizen confirmation (real policy gate).
            confirm_resp = self.client.post(
                f"/api/grievances/{gid}/confirm",
                json={"citizen_token": token},
            )
            if confirm_resp.status_code != 200:
                # Still a real call; capture the explicit refusal.
                return BackendResult(
                    success=False,
                    operation="submit_and_confirm",
                    real_call=True,
                    status="CONFIRM_REFUSED",
                    error=f"HTTP_{confirm_resp.status_code}: {confirm_resp.text[:200]}",
                    payload={"grievance_id": gid},
                )

            confirmed = confirm_resp.json()

            # 3. Read back the REAL persisted state via authenticated tracking.
            #    Success is claimed ONLY when the read-back succeeds AND the
            #    persisted status matches the confirm response — never on a
            #    bare 200 from the confirm call alone.
            track_resp = self.client.get(
                f"/api/grievances/{gid}",
                headers={"X-Citizen-Token": token},
            )
            if track_resp.status_code != 200:
                return BackendResult(
                    success=False,
                    operation="submit_and_confirm",
                    real_call=True,
                    status="READBACK_FAILED",
                    error=f"HTTP_{track_resp.status_code} on tracking read-back",
                    payload={"grievance_id": gid, "correlation_key": correlation_key},
                )
            persisted = track_resp.json()
            expected_status = confirmed.get("status", "")
            if persisted.get("status") != expected_status:
                return BackendResult(
                    success=False,
                    operation="submit_and_confirm",
                    real_call=True,
                    status="READBACK_MISMATCH",
                    error=(
                        f"persisted_status={persisted.get('status')} != "
                        f"confirmed_status={expected_status}"
                    ),
                    payload={"grievance_id": gid, "correlation_key": correlation_key},
                )

            return BackendResult(
                success=True,
                operation="submit_and_confirm",
                real_call=True,
                status=confirmed.get("status", ""),
                policy_rule=confirmed.get("policy_rule", ""),
                payload={
                    "grievance_id": gid,
                    "due_at": confirmed.get("due_at"),
                    "department_id": confirmed.get("department_id"),
                    "persisted_status": persisted.get("status"),
                    "audit_event_count": len(persisted.get("audit", [])),
                    "correlation_key": correlation_key,
                },
            )
        except Exception as exc:  # pragma: no cover - defensive
            return BackendResult(
                success=False,
                operation="submit_and_confirm",
                real_call=True,
                status="BACKEND_ERROR",
                error=f"{type(exc).__name__}: {exc}",
            )

    def duplicate_confirmation(
        self,
        *,
        grievance_id: str,
        citizen_token: str,
        correlation_key: str,
    ) -> BackendResult:
        """Replay a confirmation to verify repeat-token refusal.

        NOTE: the backend refuses a second confirm for the SAME grievance via a
        token/state guard (HTTP 409). This is NOT a general idempotency-key
        guarantee — the backend has no idempotency field and always mints a new
        grievance_id for a new draft. ``correlation_key`` is a correlation label
        only (contract gap for Samruddhi).
        """
        if self.offline or self.client is None:
            return BackendResult(
                success=False,
                operation="duplicate_confirmation",
                real_call=False,
                error="BACKEND_UNAVAILABLE_OFFLINE",
            )
        try:
            resp = self.client.post(
                f"/api/grievances/{grievance_id}/confirm",
                json={"citizen_token": citizen_token},
            )
            return BackendResult(
                success=False,  # a repeat confirm is legitimately refused
                operation="duplicate_confirmation",
                real_call=True,
                status="RETRY_REFUSED" if resp.status_code == 409 else "RETRY_UNEXPECTED",
                error=f"HTTP_{resp.status_code}",
                payload={"grievance_id": grievance_id, "correlation_key": correlation_key},
            )
        except Exception as exc:  # pragma: no cover
            return BackendResult(
                success=False,
                operation="duplicate_confirmation",
                real_call=True,
                status="BACKEND_ERROR",
                error=f"{type(exc).__name__}: {exc}",
            )
