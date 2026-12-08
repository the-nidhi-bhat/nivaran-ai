"""M4/M3 — Typed, Nidhi-owned adapter to Samruddhi's REAL backend API.

This adapter calls the existing FastAPI routes in ``app.main`` through a
FastAPI ``TestClient`` against the configured SQLite database. It does NOT invent
endpoints and does NOT create a second database. Every result is backed by a
real HTTP call and real persisted state; ``real_call`` is always True.

A caller can supply ``offline=True`` only for explicit no-backend dependency
tests; in that case ``real_call`` is False and the result is clearly labelled
as a test double. No result is ever presented as persisted unless it truly is.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from fastapi.testclient import TestClient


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
        self.client: Optional[TestClient] = None

        if offline:
            return

        from app.main import create_app

        app = create_app(data_dir=data_dir)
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
                    error=f"HTTP_{draft_resp.status_code}",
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
                    error=f"HTTP_{confirm_resp.status_code}",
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
                error=type(exc).__name__,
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
                error=type(exc).__name__,
            )

    # ------------------------------------------------------------------
    # M4 — authorized officer / citizen actions on EXISTING endpoints only
    # ------------------------------------------------------------------

    def get_officer_queue(self, *, access_token: str) -> BackendResult:
        """GET /api/officer/queue using an authenticated staff session."""
        if self.offline or self.client is None:
            return BackendResult(success=False, operation="get_officer_queue",
                                 real_call=False, error="BACKEND_UNAVAILABLE_OFFLINE")
        try:
            resp = self.client.get("/api/officer/queue",
                                   headers={"Authorization": f"Bearer {access_token}"})
            if resp.status_code != 200:
                return BackendResult(success=False, operation="get_officer_queue",
                                     real_call=True, status="DENIED",
                                     error=f"HTTP_{resp.status_code}")
            data = resp.json()
            # Expose only safe, non-PII work-order metadata (no descriptions,
            # no citizen tokens) so callers can reference real work-order ids.
            safe_orders = [
                {
                    "work_order_id": w.get("work_order_id"),
                    "grievance_id": w.get("grievance_id"),
                    "department_id": w.get("department_id"),
                    "state": w.get("state"),
                    "idempotency_key": w.get("idempotency_key"),
                }
                for w in data.get("work_orders", [])
            ]
            return BackendResult(
                success=True, operation="get_officer_queue", real_call=True,
                status="OK",
                payload={"case_count": len(data.get("cases", [])),
                         "work_order_count": len(data.get("work_orders", [])),
                         "work_orders": safe_orders},
            )
        except Exception as exc:  # pragma: no cover
            return BackendResult(success=False, operation="get_officer_queue",
                                 real_call=True, status="BACKEND_ERROR",
                                 error=type(exc).__name__)

    def complete_work_order(self, *, order_id: str, completion_note: str,
                            access_token: str) -> BackendResult:
        """POST /api/officer/work-orders/{id}/complete — real persisted completion.

        Success is claimed only after the officer queue read-back shows the work
        order in state COMPLETED. No false success on a failed write.
        """
        if self.offline or self.client is None:
            return BackendResult(success=False, operation="complete_work_order",
                                 real_call=False, error="BACKEND_UNAVAILABLE_OFFLINE")
        try:
            resp = self.client.post(
                f"/api/officer/work-orders/{order_id}/complete",
                json={"completion_note": completion_note},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if resp.status_code not in (200, 201):
                return BackendResult(success=False, operation="complete_work_order",
                                     real_call=True,
                                     status="DENIED" if resp.status_code == 403 else
                                           ("NOT_FOUND" if resp.status_code == 404 else
                                            ("ALREADY_COMPLETED" if resp.status_code == 409
                                             else "REJECTED")),
                                     error=f"HTTP_{resp.status_code}")
            confirmed = resp.json()

            # Read-back verification via the real queue endpoint.
            q = self.client.get("/api/officer/queue",
                                headers={"Authorization": f"Bearer {access_token}"})
            if q.status_code != 200:
                return BackendResult(success=False, operation="complete_work_order",
                                     real_call=True, status="READBACK_FAILED",
                                     error=f"HTTP_{q.status_code} on queue read-back")
            orders = q.json().get("work_orders", [])
            persisted = next((o for o in orders
                              if o.get("work_order_id") == order_id or
                              o.get("id") == order_id or
                              o.get("idempotency_key") == f"initial-route:{order_id}"), None)
            if not persisted or str(persisted.get("state", "")).upper() != "COMPLETED":
                return BackendResult(success=False, operation="complete_work_order",
                                     real_call=True, status="READBACK_MISMATCH",
                                     error="work order not COMPLETED on read-back")
            return BackendResult(
                success=True, operation="complete_work_order", real_call=True,
                status="COMPLETED", policy_rule="WORK_COMPLETED",
                payload={"work_order_id": order_id,
                         "grievance_status": confirmed.get("grievance_status")},
            )
        except Exception as exc:  # pragma: no cover
            return BackendResult(success=False, operation="complete_work_order",
                                 real_call=True, status="BACKEND_ERROR",
                                 error=type(exc).__name__)

    def submit_feedback(self, *, grievance_id: str, citizen_token: str,
                        fixed: bool, note: str = "") -> BackendResult:
        """POST /api/grievances/{gid}/feedback — real feedback with read-back.

        Success is claimed only when an authenticated GET /api/grievances/{gid}
        read-back confirms the status transition the backend advertised:
        REOPENED for ``fixed=False``, and CLOSED (or the disclosed HUMAN_REVIEW
        state) for ``fixed=True``. A 2xx POST alone is not proof of persistence.
        """
        if self.offline or self.client is None:
            return BackendResult(success=False, operation="submit_feedback",
                                 real_call=False, error="BACKEND_UNAVAILABLE_OFFLINE")
        try:
            resp = self.client.post(
                f"/api/grievances/{grievance_id}/feedback",
                json={"citizen_token": citizen_token, "fixed": fixed, "note": note},
            )
            if resp.status_code not in (200, 201):
                return BackendResult(success=False, operation="submit_feedback",
                                     real_call=True, status="REJECTED",
                                     error=f"HTTP_{resp.status_code}")
            data = resp.json()
            advertised_status = str(data.get("status") or "")

            # Read back the persisted status with the same citizen token.
            track = self.client.get(
                f"/api/grievances/{grievance_id}",
                headers={"X-Citizen-Token": citizen_token},
            )
            if track.status_code != 200:
                return BackendResult(
                    success=False, operation="submit_feedback", real_call=True,
                    status="READBACK_FAILED",
                    error=f"HTTP_{track.status_code} on tracking read-back",
                    payload={"grievance_id": grievance_id,
                             "advertised_status": advertised_status},
                )
            persisted_status = str(track.json().get("status") or "")

            expected = {"REOPENED"} if not fixed else {"CLOSED", "HUMAN_REVIEW"}
            if advertised_status not in expected or persisted_status != advertised_status:
                return BackendResult(
                    success=False, operation="submit_feedback", real_call=True,
                    status="READBACK_MISMATCH",
                    error=(f"advertised_status={advertised_status!r} "
                           f"persisted_status={persisted_status!r} "
                           f"expected={sorted(expected)}"),
                    payload={"grievance_id": grievance_id,
                             "advertised_status": advertised_status,
                             "persisted_status": persisted_status},
                )

            return BackendResult(
                success=True, operation="submit_feedback", real_call=True,
                status=persisted_status,
                policy_rule=data.get("policy_rule", ""),
                payload={"grievance_id": grievance_id,
                         "auto_closed": data.get("auto_closed", False),
                         "persisted_status": persisted_status},
            )
        except Exception as exc:  # pragma: no cover
            return BackendResult(success=False, operation="submit_feedback",
                                 real_call=True, status="BACKEND_ERROR",
                                 error=type(exc).__name__)

    def get_audit(self, *, access_token: str) -> BackendResult:
        """GET /api/officer/audit with an authenticated staff session."""
        if self.offline or self.client is None:
            return BackendResult(success=False, operation="get_audit",
                                 real_call=False, error="BACKEND_UNAVAILABLE_OFFLINE")
        try:
            resp = self.client.get("/api/officer/audit",
                                   headers={"Authorization": f"Bearer {access_token}"})
            if resp.status_code != 200:
                return BackendResult(success=False, operation="get_audit",
                                     real_call=True, status="DENIED",
                                     error=f"HTTP_{resp.status_code}")
            events = resp.json()
            return BackendResult(success=True, operation="get_audit", real_call=True,
                                 status="OK",
                                 payload={"event_count": len(events)})
        except Exception as exc:  # pragma: no cover
            return BackendResult(success=False, operation="get_audit",
                                 real_call=True, status="BACKEND_ERROR",
                                 error=type(exc).__name__)

    def get_insights(self, *, access_token: str, simulate_days_ahead: int = 0) -> BackendResult:
        """GET /api/officer/insights — real read-only incident/SLA insights."""
        if self.offline or self.client is None:
            return BackendResult(success=False, operation="get_insights",
                                 real_call=False, error="BACKEND_UNAVAILABLE_OFFLINE")
        try:
            resp = self.client.get(
                f"/api/officer/insights?simulate_days_ahead={simulate_days_ahead}",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if resp.status_code != 200:
                return BackendResult(success=False, operation="get_insights",
                                     real_call=True, status="DENIED",
                                     error=f"HTTP_{resp.status_code}")
            data = resp.json()
            return BackendResult(
                success=True, operation="get_insights", real_call=True, status="OK",
                payload={"incident_groups": len(data.get("incident_candidates", [])),
                         "sla_alerts": len(data.get("sla_alerts", []))},
            )
        except Exception as exc:  # pragma: no cover
            return BackendResult(success=False, operation="get_insights",
                                 real_call=True, status="BACKEND_ERROR",
                                 error=type(exc).__name__)

    def persist_reviewed_group(self, *, access_token: str, grievance_ids: list[str]) -> BackendResult:
        """Record an officer-selected subset of a current backend incident candidate."""
        operation = "persist_reviewed_group"
        if self.client is None:
            return BackendResult(False, operation, False, error="BACKEND_UNAVAILABLE_OFFLINE")
        members = sorted(set(grievance_ids))
        if len(members) < 2:
            return BackendResult(False, operation, False, status="TWO_MEMBERS_REQUIRED")
        headers = {"Authorization": f"Bearer {access_token}"}
        # A retry uses the same group and the backend's unique membership pairs.
        group_id = "INC-" + hashlib.sha256(json.dumps(members).encode()).hexdigest()
        try:
            insights = self.client.get("/api/officer/insights", headers=headers)
            insights.raise_for_status()
            candidates = insights.json()["incident_candidates"]
            if not any(set(members).issubset(item["grievance_ids"]) for item in candidates):
                return BackendResult(False, operation, True, status="NO_CURRENT_CANDIDATE")
            group = self.client.post("/api/incident-groups", headers=headers, json={
                "incident_id": group_id, "rationale": "Officer reviewed category and broad locality."
            })
            if group.status_code != 409:
                group.raise_for_status()
            path = f"/api/incident-groups/{group_id}"
            current = self.client.get(path, headers=headers)
            current.raise_for_status()
            existing = {row["grievance_id"] for row in current.json()["members"]}
            if not existing.issubset(members):
                return BackendResult(False, operation, True, status="MEMBERSHIP_CONFLICT")
            for gid in members:
                if gid not in existing:
                    response = self.client.post("/api/incident-members", headers=headers, json={
                        "incident_id": group_id, "grievance_id": gid
                    })
                    response.raise_for_status()
            verified = self.client.get(path, headers=headers)
            verified.raise_for_status()
            if {row["grievance_id"] for row in verified.json()["members"]} != set(members):
                return BackendResult(False, operation, True, status="READBACK_MISMATCH")
            return BackendResult(True, operation, True, status="OPEN",
                                 payload={"incident_id": group_id, "grievance_ids": members})
        except Exception as exc:
            response = getattr(exc, "response", None)
            error = f"HTTP_{response.status_code}" if response is not None else type(exc).__name__
            return BackendResult(False, operation, True, status="GROUP_WRITE_UNVERIFIED",
                                 error=error, payload={"incident_id": group_id})
