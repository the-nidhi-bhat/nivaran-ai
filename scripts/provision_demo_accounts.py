"""Provision four isolated synthetic acceptance accounts against a running backend."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import urllib.request


PASSWORD = "Nivaran synthetic account 2026!"


def post(base_url: str, path: str, payload: dict, token: str | None = None,
         extra_headers: dict[str, str] | None = None) -> dict:
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if extra_headers:
        headers.update(extra_headers)
    request = urllib.request.Request(base_url.rstrip("/") + path, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Provisioning failed: HTTP {exc.code}: {detail}") from exc


def login(base_url: str, identifier: str, password: str) -> dict:
    return post(base_url, "/api/auth/login", {"identifier": identifier, "password": password})


def provision_or_login(base_url: str, path: str, payload: dict,
                       token: str | None = None,
                       extra_headers: dict[str, str] | None = None) -> dict:
    try:
        return post(base_url, path, payload, token=token, extra_headers=extra_headers)
    except RuntimeError as exc:
        if "HTTP 409" not in str(exc):
            raise
        return login(base_url, payload["username"], payload["password"])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--bootstrap-token", default=os.getenv("NIVARAN_AUTH_BOOTSTRAP_TOKEN", ""))
    args = parser.parse_args()

    if not args.bootstrap_token:
        raise SystemExit("Set NIVARAN_AUTH_BOOTSTRAP_TOKEN before provisioning")

    citizen = provision_or_login(args.base_url, "/api/auth/register", {
        "username": "demo-citizen",
        "email": "demo-citizen@example.test",
        "password": PASSWORD,
        "preferred_language": "en",
        "district_code": "485",
        "subdistrict_code": "4102",
        "locality_code": "VILLAGE:544811",
    })
    admin = provision_or_login(args.base_url, "/api/auth/bootstrap-admin", {
        "username": "demo-regional-admin",
        "email": "demo-admin@example.test",
        "password": PASSWORD,
        "preferred_language": "en",
        "authorized_district_code": "485",
        "delegated_roles": ["officer", "auditor"],
        "max_direct_staff": 20,
        "bootstrap_token": args.bootstrap_token,
    }, extra_headers={"X-Auth-Bootstrap-Token": args.bootstrap_token})
    admin_token = admin["access_token"]
    officer = provision_or_login(args.base_url, "/api/auth/staff", {
        "username": "demo-officer",
        "email": "demo-officer@example.test",
        "password": PASSWORD,
        "role": "officer",
        "department_assignment": "D002",
        "authorized_district_code": "485",
    }, token=admin_token)
    auditor = provision_or_login(args.base_url, "/api/auth/staff", {
        "username": "demo-auditor",
        "email": "demo-auditor@example.test",
        "password": PASSWORD,
        "role": "auditor",
        "authorized_district_code": "485",
    }, token=admin_token)

    print(json.dumps({
        "accounts": {
            "citizen": "demo-citizen",
            "officer": "demo-officer",
            "regional_admin": "demo-regional-admin",
            "auditor": "demo-auditor",
        },
        "password": PASSWORD,
        "scope": "Synthetic Nanded district demonstration scope",
        "operational_db": "No real database credentials or secrets are included.",
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
