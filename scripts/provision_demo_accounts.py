"""Provision four isolated synthetic acceptance accounts against a running backend."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import ipaddress
import urllib.request
from urllib.parse import urlsplit


PASSWORD_ENV = {
    "citizen": "NIVARAN_DEMO_CITIZEN_PASSWORD",
    "regional_admin": "NIVARAN_DEMO_REGIONAL_ADMIN_PASSWORD",
    "officer": "NIVARAN_DEMO_OFFICER_PASSWORD",
    "auditor": "NIVARAN_DEMO_AUDITOR_PASSWORD",
}


def load_passwords(environ=None, prompt=getpass.getpass) -> dict[str, str]:
    environment = os.environ if environ is None else environ
    passwords = {
        role: environment.get(variable) or prompt(f"Password for synthetic {role} account: ")
        for role, variable in PASSWORD_ENV.items()
    }
    if any(not 12 <= len(password) <= 128 for password in passwords.values()):
        raise SystemExit("Each synthetic account password must be 12 to 128 characters.")
    if len(set(passwords.values())) != len(passwords):
        raise SystemExit("Each synthetic account must have a distinct password.")
    return passwords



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

    target = urlsplit(args.base_url)
    try:
        loopback = ipaddress.ip_address(target.hostname or "").is_loopback
    except ValueError:
        loopback = target.hostname == "localhost"
    if not loopback or target.scheme not in {"http", "https"} or target.username or target.password:
        raise SystemExit("Demo provisioning requires a local loopback URL")

    passwords = load_passwords()
    citizen = provision_or_login(args.base_url, "/api/auth/register", {
        "username": "demo-citizen",
        "email": "demo-citizen@example.test",
        "password": passwords["citizen"],
        "preferred_language": "en",
        "district_code": "NANDED-DEMO",
        "subdistrict_code": "HADGAON-DEMO",
        "locality_code": "VILLAGE:DEMO-001",
    })
    admin = provision_or_login(args.base_url, "/api/auth/bootstrap-admin", {
        "username": "demo-regional-admin",
        "email": "demo-admin@example.test",
        "password": passwords["regional_admin"],
        "preferred_language": "en",
        "authorized_district_code": "NANDED-DEMO",
        "delegated_roles": ["officer", "auditor"],
        "max_direct_staff": 20,
    }, extra_headers={"X-Auth-Bootstrap-Token": args.bootstrap_token})
    admin_token = admin["access_token"]
    officer = provision_or_login(args.base_url, "/api/auth/staff", {
        "username": "demo-officer",
        "email": "demo-officer@example.test",
        "password": passwords["officer"],
        "role": "officer",
        "department_assignment": "D002",
        "authorized_district_code": "NANDED-DEMO",
    }, token=admin_token)
    auditor = provision_or_login(args.base_url, "/api/auth/staff", {
        "username": "demo-auditor",
        "email": "demo-auditor@example.test",
        "password": passwords["auditor"],
        "role": "auditor",
        "authorized_district_code": "NANDED-DEMO",
    }, token=admin_token)

    print(json.dumps({
        "accounts": {
            "citizen": "demo-citizen",
            "officer": "demo-officer",
            "regional_admin": "demo-regional-admin",
            "auditor": "demo-auditor",
        },
        "scope": "Synthetic Nanded district demonstration scope",
        "operational_db": "No real database credentials or secrets are included.",
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
