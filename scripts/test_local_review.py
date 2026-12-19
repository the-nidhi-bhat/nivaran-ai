"""Review-only tests. Run with backend on PYTHONPATH and a disposable DB."""
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import local_review as review


class ReviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_expired_handle_cannot_reach_upstream(self):
        req = SimpleNamespace(headers={"x-review-id": "expired", "x-review-action": "request"})
        with patch.dict(review.sessions, {"expired": ("test-only", 1)}, clear=True):
            self.assertEqual((await review.dispatch(req, None)).status_code, 401)
            self.assertFalse(review.sessions)

    async def test_private_operations_and_external_urls_fail_closed(self):
        with patch.dict(review.sessions, {"local": ("test-only", 9999999999)}, clear=True):
            for path in ("/api/auth/login", "/api/auth/recovery-code", "https://example.invalid/api/auth/me", "/health"):
                req = SimpleNamespace(headers={
                    "x-review-id": "local", "x-review-action": "request",
                    "x-review-path": path, "x-review-method": "POST",
                })
                self.assertEqual((await review.dispatch(req, None)).status_code, 403)

    def test_database_with_non_synthetic_reference_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"wrong.db"
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE departments (department_id, source, mock_webhook_id)")
            con.execute("INSERT INTO departments VALUES ('other','other','other')")
            con.commit()
            con.close()
            with patch.object(review, "DB", db):
                self.assertFalse(review.synthetic_database())

    def test_disabled_or_production_denied_before_vault_access(self):
        for flag, env in (("0","development"), ("1","production")):
            with patch.dict(os.environ, NIVARAN_LOCAL_DEMO=flag, NODE_ENV=env):
                self.assertFalse(review.enabled(None))


if __name__ == "__main__":
    unittest.main()
