import os
import tempfile
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import User, Workspace, WorkspaceSetting


class AllModulesEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._db_path = os.path.join(cls._tmpdir.name, "test_e2e.db")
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

        db = cls.TestingSessionLocal()
        try:
            u = User(full_name="E2E Lead", email="e2e@example.com", password_hash=hash_password("StrongPass123!"))
            db.add(u)
            db.flush()
            ws = Workspace(owner_id=u.id, name="E2E WS", business_name="E2E SaaS", industry="SaaS & Technology")
            db.add(ws)
            db.flush()
            db.add(WorkspaceSetting(workspace_id=ws.id, ai_provider="none"))
            db.commit()
            cls.ws_id = ws.id
            cls.headers = {"Authorization": f"Bearer {create_access_token(u.id, u.email)}"}
        finally:
            db.close()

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

    def test_health_and_demo_data_lifecycle(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertFalse(health.json()["external_ads_connected"])

        load = self.client.post(f"/api/workspace/demo-data/load?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(load.status_code, 200)
        self.assertTrue(load.json()["has_demo_data"])

        dash = self.client.get(f"/api/dashboard?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(dash.status_code, 200)
        self.assertGreater(dash.json()["kpis"]["total_campaigns"], 0)

        clr = self.client.post(f"/api/workspace/demo-data/clear?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(clr.status_code, 200)
        self.assertFalse(clr.json()["has_demo_data"])

    def test_studio_campaign_content_calendar_intelligence_assistant_flow(self):
        # 1. AI Marketing Studio -> generate & convert to campaign
        strat_res = self.client.post(
            f"/api/studio/generate?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "business_name": "E2E SaaS",
                "industry": "SaaS & Technology",
                "product_name": "MarketPulse",
                "product_description": "Automated revenue analytics suite for modern marketers.",
                "target_audience": "Growth Marketers",
                "campaign_budget": 8000,
                "preferred_platforms": ["Search Ads", "LinkedIn"],
            },
        )
        self.assertEqual(strat_res.status_code, 200, strat_res.text)
        strat_id = strat_res.json()["id"]
        self.assertEqual(strat_res.json()["generation_mode"], "local_engine")

        conv_res = self.client.post(
            f"/api/studio/strategies/{strat_id}/convert-to-campaign?workspace_id={self.ws_id}",
            headers=self.headers,
        )
        self.assertEqual(conv_res.status_code, 200, conv_res.text)
        camp_id = conv_res.json()["campaign_id"]

        # 2. Campaign Manager -> toggle status + log metrics + detail + compare
        tog = self.client.post(f"/api/campaigns/{camp_id}/toggle-status?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(tog.status_code, 200)
        self.assertEqual(tog.json()["status"], "Active")

        met = self.client.post(
            f"/api/campaigns/{camp_id}/metrics?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "date": "2026-01-20",
                "impressions": 2000,
                "reach": 1600,
                "clicks": 80,
                "engagements": 110,
                "conversions": 8,
                "spend": 100.0,
                "revenue": 400.0,
            },
        )
        self.assertEqual(met.status_code, 200, met.text)

        det = self.client.get(f"/api/campaigns/{camp_id}?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(det.status_code, 200)
        self.assertEqual(det.json()["metrics"]["roas"], 4.0)

        cmp_res = self.client.get(f"/api/campaigns/compare?workspace_id={self.ws_id}&ids={camp_id}", headers=self.headers)
        self.assertEqual(cmp_res.status_code, 200)
        self.assertEqual(len(cmp_res.json()), 1)

        # 3. AI Content Studio -> generate + save
        gen_c = self.client.post(
            f"/api/content/generate?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "product_service": "MarketPulse",
                "content_type": "Responsive Search Ad Copy",
                "target_audience": "Growth Marketers",
                "platform": "Search Ads",
                "variations_count": 2,
            },
        )
        self.assertEqual(gen_c.status_code, 200, gen_c.text)
        save_c = self.client.post(
            f"/api/content?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "title": "MarketPulse Search Copy",
                "content_type": "Responsive Search Ad Copy",
                "platform": "Search Ads",
                "body": gen_c.json()["primary"],
                "variations": gen_c.json()["variations"],
                "hashtags": gen_c.json()["hashtags"],
            },
        )
        self.assertEqual(save_c.status_code, 200, save_c.text)
        content_id = save_c.json()["id"]

        # 4. Content Calendar -> create & update event
        cal = self.client.post(
            f"/api/calendar?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "title": "Search Copy Launch",
                "platform": "Search Ads",
                "scheduled_at": "2026-02-01T10:00",
                "campaign_id": camp_id,
                "content_id": content_id,
            },
        )
        self.assertEqual(cal.status_code, 200, cal.text)

        # 5. Audience Intelligence & Competitor Research
        aud = self.client.post(
            f"/api/intelligence/audience?workspace_id={self.ws_id}",
            headers=self.headers,
            json={"name": "VP Marketing", "size_estimate": 25000, "age_range": "30-45"},
        )
        self.assertEqual(aud.status_code, 200, aud.text)
        aud_list = self.client.get(f"/api/intelligence/audience?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(aud_list.status_code, 200)
        self.assertEqual(aud_list.json()["total_estimated_reach"], 25000)

        comp = self.client.post(
            f"/api/intelligence/competitors?workspace_id={self.ws_id}",
            headers=self.headers,
            json={"name": "RivalMetric", "engagement_rate": 2.8, "strengths": ["Brand"], "weaknesses": ["Slow UI"]},
        )
        self.assertEqual(comp.status_code, 200, comp.text)

        # 6. Global Search & Global Assistant
        search = self.client.get(f"/api/workspace/search?workspace_id={self.ws_id}&q=MarketPulse", headers=self.headers)
        self.assertEqual(search.status_code, 200)
        self.assertGreaterEqual(len(search.json()), 2)

        chat = self.client.post(
            f"/api/assistant/chat?workspace_id={self.ws_id}",
            headers=self.headers,
            json={"message": "Suggest ways to improve my ROAS", "current_page": "/analytics"},
        )
        self.assertEqual(chat.status_code, 200, chat.text)
        self.assertIn("ROAS", chat.json()["content"])


if __name__ == "__main__":
    unittest.main()
