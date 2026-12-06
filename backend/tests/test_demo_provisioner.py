import pytest

from scripts.provision_demo_accounts import PASSWORD_ENV, load_passwords, provision_or_login


def _environment():
    return {
        variable: f"synthetic-{role}-password-2026"
        for role, variable in PASSWORD_ENV.items()
    }


def test_provisioner_uses_four_distinct_passwords_without_prompting():
    passwords = load_passwords(_environment(), prompt=lambda _: pytest.fail("unexpected prompt"))

    assert set(passwords) == {"citizen", "regional_admin", "officer", "auditor"}
    assert len(set(passwords.values())) == 4


def test_provisioner_prompts_for_missing_passwords_and_never_accepts_duplicates():
    calls = []

    def prompt(label):
        calls.append(label)
        role = label.split(" synthetic ", 1)[1].split(" ", 1)[0]
        return "synthetic-password-for-" + role

    passwords = load_passwords({}, prompt=prompt)

    assert len(calls) == 4
    assert len(set(passwords.values())) == 4
    with pytest.raises(SystemExit, match="distinct password"):
        load_passwords({variable: "same-password-for-all-roles" for variable in PASSWORD_ENV.values()})


def test_provisioner_rejects_short_passwords_without_echoing_them():
    values = _environment()
    values[PASSWORD_ENV["officer"]] = "short"

    with pytest.raises(SystemExit, match="12 to 128 characters") as error:
        load_passwords(values)

    assert "short" not in str(error.value)


def test_staff_provisioning_forwards_admin_bearer_token(monkeypatch):
    observed = {}

    def fake_post(base_url, path, payload, token=None, extra_headers=None):
        observed.update(base_url=base_url, path=path, payload=payload, token=token, extra_headers=extra_headers)
        return {"user": {"user_id": 7}}

    monkeypatch.setattr("scripts.provision_demo_accounts.post", fake_post)

    result = provision_or_login(
        "http://127.0.0.1:8000",
        "/api/auth/staff",
        {"username": "synthetic-officer"},
        token="synthetic-admin-token",
    )

    assert result == {"user": {"user_id": 7}}
    assert observed == {
        "base_url": "http://127.0.0.1:8000",
        "path": "/api/auth/staff",
        "payload": {"username": "synthetic-officer"},
        "token": "synthetic-admin-token",
        "extra_headers": None,
    }
