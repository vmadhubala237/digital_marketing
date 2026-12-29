import os
import tempfile
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.auth import (
    create_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.config import _parse_bool, _resolve_secret_key
from app.database import Base, get_db
from app.main import app
from app.models import TeamMember, User, Workspace, WorkspaceSetting
from app.security import decrypt_secret, encrypt_secret, mask_secret, rate_limiter


class SecurityAndAuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._db_path = os.path.join(cls._tmpdir.name, "test_security.db")
        cls.engine = create_engine(
            f"sqlite:///{cls._db_path}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(cls.engine, "connect")
        def _fk(dbapi_connection, _):
            cur = dbapi_connection.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        cls.TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        Base.metadata.create_all(bind=cls.engine)

        def override_get_db():
            db_sess = cls.TestingSessionLocal()
            try:
                yield db_sess
            finally:
                db_sess.close()

        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        cls.engine.dispose()
        cls._tmpdir.cleanup()

    def setUp(self):
        rate_limiter.reset_all()

    def test_production_secret_key_validation_and_demo_mode_defaults(self):
        old = os.environ.get("SECRET_KEY")
        try:
            os.environ["SECRET_KEY"] = "change-this-weak-key"
            with self.assertRaises(RuntimeError):
                _resolve_secret_key("production")
            os.environ["SECRET_KEY"] = "A" * 40
            self.assertEqual(_resolve_secret_key("production"), "A" * 40)
            self.assertFalse(_parse_bool(None, default=False))
            self.assertTrue(_parse_bool("true", default=False))
        finally:
            if old is None:
                os.environ.pop("SECRET_KEY", None)
            else:
                os.environ["SECRET_KEY"] = old

    def test_password_hashing_and_legacy_upgrade(self):
        # Verify legacy 3-part format compatibility
        import hashlib, secrets
        salt = secrets.token_hex(16)
        dk = hashlib.pbkdf2_hmac("sha256", b"LegacyPass123!", salt.encode(), 120_000)
        legacy_hash = f"pbkdf2_sha256${salt}${dk.hex()}"
        self.assertTrue(verify_password("LegacyPass123!", legacy_hash))
        self.assertFalse(verify_password("WrongPass!", legacy_hash))
        self.assertTrue(needs_rehash(legacy_hash))

        modern_hash = hash_password("ModernPass123!")
        self.assertTrue(verify_password("ModernPass123!", modern_hash))
        self.assertFalse(needs_rehash(modern_hash))

    def test_llm_secret_encryption_and_masking(self):
        raw_key = "sk-test-1234567890abcdef"
        enc = encrypt_secret(raw_key)
        self.assertTrue(enc.startswith("enc:v1:"))
        self.assertNotIn(raw_key, enc)
        self.assertEqual(decrypt_secret(enc), raw_key)
        self.assertEqual(mask_secret(enc), "••••cdef")
        # Legacy plaintext backward compatibility
        self.assertEqual(decrypt_secret(raw_key), raw_key)

    def test_register_login_refresh_logout_and_revocation(self):
        # Weak password rejected
        bad = self.client.post("/api/auth/register", json={
            "full_name": "Test User",
            "email": "weak@example.com",
            "password": "short",
            "company_name": "Weak Co",
            "load_demo_data": False,
        })
        self.assertEqual(bad.status_code, 422)

        reg = self.client.post("/api/auth/register", json={
            "full_name": "Alice Smith",
            "email": "alice@example.com",
            "password": "AlicePass123!",
            "company_name": "Alice Corp",
            "load_demo_data": False,
        })
        self.assertEqual(reg.status_code, 201, reg.text)
        self.assertEqual(reg.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(reg.headers.get("Cache-Control"), "no-store")
        body = reg.json()
        access1 = body["access_token"]
        refresh1 = body["refresh_token"]
        ws_id = body["workspaces"][0]["id"]

        # Valid access token works
        me = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {access1}"})
        self.assertEqual(me.status_code, 200)

        # Refresh rotates tokens and revokes previous access/refresh
        ref = self.client.post("/api/auth/refresh", json={"refresh_token": refresh1})
        self.assertEqual(ref.status_code, 200, ref.text)
        access2 = ref.json()["access_token"]
        refresh2 = ref.json()["refresh_token"]
        self.assertNotEqual(refresh1, refresh2)

        # Old access token from rotated session is rejected
        me_old = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {access1}"})
        self.assertEqual(me_old.status_code, 401)

        # Store encrypted LLM key via settings endpoint and verify no plaintext returned
        set_res = self.client.put(
            f"/api/workspace/settings?workspace_id={ws_id}",
            headers={"Authorization": f"Bearer {access2}"},
            json={"ai_provider": "openai", "ai_api_key": "sk-live-secret-9988"},
        )
        self.assertEqual(set_res.status_code, 200, set_res.text)
        self.assertTrue(set_res.json()["ai_key_configured"])
        self.assertEqual(set_res.json()["ai_key_hint"], "••••9988")
        self.assertNotIn("sk-live-secret-9988", set_res.text)

        # Verify DB value is encrypted
        db = self.TestingSessionLocal()
        try:
            ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == ws_id).first()
            self.assertTrue(ws_s.ai_api_key.startswith("enc:v1:"))
        finally:
            db.close()

        # Reusing old refresh token triggers session family revocation
        reuse = self.client.post("/api/auth/refresh", json={"refresh_token": refresh1})
        self.assertEqual(reuse.status_code, 401)
        me_after_reuse = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {access2}"})
        self.assertEqual(me_after_reuse.status_code, 401)

        # Re-login and test explicit logout revocation
        login_res = self.client.post("/api/auth/login", json={
            "email": "alice@example.com",
            "password": "AlicePass123!",
        })
        self.assertEqual(login_res.status_code, 200)
        tok = login_res.json()["access_token"]
        out_res = self.client.post("/api/auth/logout", headers={"Authorization": f"Bearer {tok}"})
        self.assertEqual(out_res.status_code, 200)
        me_revoked = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
        self.assertEqual(me_revoked.status_code, 401)

    def test_workspace_isolation_and_rbac_roles(self):
        db = self.TestingSessionLocal()
        try:
            owner = User(full_name="Owner", email="rbac_owner@example.com", password_hash=hash_password("Pass1234!"))
            viewer = User(full_name="Viewer", email="rbac_viewer@example.com", password_hash=hash_password("Pass1234!"))
            analyst = User(full_name="Analyst", email="rbac_analyst@example.com", password_hash=hash_password("Pass1234!"))
            outsider = User(full_name="Outsider", email="rbac_outsider@example.com", password_hash=hash_password("Pass1234!"))
            db.add_all([owner, viewer, analyst, outsider])
            db.flush()

            ws = Workspace(owner_id=owner.id, name="RBAC WS", business_name="RBAC Biz")
            db.add(ws)
            db.flush()
            db.add(WorkspaceSetting(workspace_id=ws.id, ai_provider="none"))
            db.add_all([
                TeamMember(workspace_id=ws.id, name="Owner", email=owner.email, role="Admin", status="Active"),
                TeamMember(workspace_id=ws.id, name="Viewer", email=viewer.email, role="Viewer", status="Active"),
                TeamMember(workspace_id=ws.id, name="Analyst", email=analyst.email, role="Analyst", status="Active"),
            ])
            db.commit()
            ws_id = ws.id
            h_owner = {"Authorization": f"Bearer {create_access_token(owner.id, owner.email)}"}
            h_viewer = {"Authorization": f"Bearer {create_access_token(viewer.id, viewer.email)}"}
            h_analyst = {"Authorization": f"Bearer {create_access_token(analyst.id, analyst.email)}"}
            h_outsider = {"Authorization": f"Bearer {create_access_token(outsider.id, outsider.email)}"}
        finally:
            db.close()

        # Outsider gets 404 (cannot enumerate workspace)
        self.assertEqual(self.client.get(f"/api/campaigns?workspace_id={ws_id}", headers=h_outsider).status_code, 404)

        # Viewer can read campaigns & analytics, blocked (403) from creating campaigns or updating settings
        self.assertEqual(self.client.get(f"/api/campaigns?workspace_id={ws_id}", headers=h_viewer).status_code, 200)
        self.assertEqual(self.client.get(f"/api/analytics?workspace_id={ws_id}", headers=h_viewer).status_code, 200)
        viewer_write = self.client.post(
            f"/api/campaigns?workspace_id={ws_id}",
            headers=h_viewer,
            json={
                "name": "Blocked Campaign",
                "platform": "Search Ads",
                "budget": 1000,
                "daily_budget": 50,
                "start_date": "2026-01-01",
                "end_date": "2026-01-31",
            },
        )
        self.assertEqual(viewer_write.status_code, 403)

        # Analyst can upload CSV campaign report, blocked (403) from creating campaigns or changing settings
        csv_res = self.client.post(
            f"/api/campaign-optimization/reports?workspace_id={ws_id}",
            headers=h_analyst,
            data={"platform": "Google Ads", "period": "Jan 2026"},
            files={"file": ("analyst.csv", b"Campaign,Impr.,Clicks,Cost\nTest,100,10,5\n", "text/csv")},
        )
        self.assertEqual(csv_res.status_code, 201, csv_res.text)
        analyst_settings = self.client.put(
            f"/api/workspace/settings?workspace_id={ws_id}",
            headers=h_analyst,
            json={"notify_ai_tasks": False},
        )
        self.assertEqual(analyst_settings.status_code, 403)

        # Owner (Admin) succeeds on both
        owner_camp = self.client.post(
            f"/api/campaigns?workspace_id={ws_id}",
            headers=h_owner,
            json={
                "name": "Admin Campaign",
                "platform": "Search Ads",
                "budget": 1000,
                "daily_budget": 50,
                "start_date": "2026-01-01",
                "end_date": "2026-01-31",
            },
        )
        self.assertEqual(owner_camp.status_code, 201, owner_camp.text)

    def test_login_rate_limiting(self):
        for _ in range(10):
            res = self.client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "wrong"})
            self.assertEqual(res.status_code, 401)
        limited = self.client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "wrong"})
        self.assertEqual(limited.status_code, 429)
        self.assertIn("Retry-After", limited.headers)


if __name__ == "__main__":
    unittest.main()
