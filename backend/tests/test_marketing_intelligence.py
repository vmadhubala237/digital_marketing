import os
import tempfile
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import Campaign, CampaignMetric, User, Workspace, WorkspaceSetting
from app.services.ad_connectors import GoogleAdsConnector, MetaAdsConnector
from app.services.analytics import compute_kpis_from_totals


class MarketingIntelligenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._db_path = os.path.join(cls._tmpdir.name, "test_intel.db")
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
            u = User(full_name="Analyst", email="intel@example.com", password_hash=hash_password("Pass1234!"))
            db.add(u)
            db.flush()
            ws = Workspace(owner_id=u.id, name="Intel WS", business_name="Intel Biz", industry="E-Commerce")
            db.add(ws)
            db.flush()
            db.add(WorkspaceSetting(workspace_id=ws.id, ai_provider="none"))

            c = Campaign(
                workspace_id=ws.id,
                name="Real Search Campaign",
                platform="Search Ads",
                campaign_type="Search",
                budget=5000.0,
                daily_budget=200.0,
                start_date="2026-01-01",
                end_date="2026-01-31",
                status="Active",
                is_demo=False,
            )
            db.add(c)
            db.flush()
            db.add(CampaignMetric(
                campaign_id=c.id,
                workspace_id=ws.id,
                date="2026-01-10",
                impressions=10000,
                reach=8000,
                clicks=400,
                engagements=600,
                conversions=20,
                spend=200.0,
                revenue=1000.0,
                is_demo=False,
            ))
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

    def test_kpi_formulas_and_zero_denominators(self):
        # Known values: 10k impr, 400 clicks, 20 conv, $200 spend, $1000 revenue
        k = compute_kpis_from_totals(10000, 8000, 400, 600, 20, 200.0, 1000.0)
        self.assertEqual(k["ctr"], 4.0)
        self.assertEqual(k["cpc"], 0.5)
        self.assertEqual(k["cpm"], 20.0)
        self.assertEqual(k["cpa"], 10.0)
        self.assertEqual(k["conversion_rate"], 5.0)
        self.assertEqual(k["roas"], 5.0)
        self.assertEqual(k["roi"], 400.0)

        # Zero denominators safely return 0.0 without ZeroDivisionError
        z = compute_kpis_from_totals(0, 0, 0, 0, 0, 0.0, 0.0)
        for key in ("ctr", "cpc", "cpm", "cpa", "conversion_rate", "roas", "roi", "engagement_rate"):
            self.assertEqual(z[key], 0.0)

    def test_analytics_forecast_data_origin_and_connectors(self):
        res = self.client.get(f"/api/analytics?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["data_origin"], "workspace_data")
        self.assertFalse(body["has_demo_data"])
        self.assertIn("forecast_30d", body)
        self.assertIn("roas_vs_roi", body["kpi_notes"])

        conn_res = self.client.get(f"/api/campaigns/connectors?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(conn_res.status_code, 200, conn_res.text)
        connectors = conn_res.json()["connectors"]
        self.assertEqual(len(connectors), 2)
        self.assertTrue(all(c["connected"] is False for c in connectors))
        with self.assertRaises(NotImplementedError):
            GoogleAdsConnector().fetch_campaigns("acc-1")
        with self.assertRaises(NotImplementedError):
            MetaAdsConnector().fetch_campaigns("acc-2")

    def test_optimization_confidence_and_actual_outcome(self):
        gen = self.client.post(f"/api/optimization/generate?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(gen.status_code, 200, gen.text)
        recs = gen.json()
        self.assertGreater(len(recs), 0)
        self.assertIn("confidence_level", recs[0])
        self.assertIn("actual_outcome", recs[0])

        rec_id = recs[0]["id"]
        upd = self.client.put(
            f"/api/optimization/{rec_id}/status?workspace_id={self.ws_id}",
            headers=self.headers,
            json={"status": "Implemented", "actual_outcome": "Observed +14% ROAS after 7 days"},
        )
        self.assertEqual(upd.status_code, 200, upd.text)
        self.assertEqual(upd.json()["status"], "Implemented")
        self.assertEqual(upd.json()["actual_outcome"], "Observed +14% ROAS after 7 days")

    def test_reports_pdf_and_csv_generation(self):
        gen = self.client.post(
            f"/api/reports/generate?workspace_id={self.ws_id}",
            headers=self.headers,
            json={"title": "Q1 Performance Audit", "report_type": "Campaign Performance Report"},
        )
        self.assertEqual(gen.status_code, 200, gen.text)
        rep_id = gen.json()["id"]

        pdf = self.client.get(f"/api/reports/{rep_id}/download/pdf?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.headers["content-type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF-"))

        csv_res = self.client.get(f"/api/reports/{rep_id}/download/csv?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("Real Search Campaign", csv_res.text)

    def test_campaign_optimization_report_includes_roi_and_origin(self):
        csv_bytes = b"Campaign,Impressions,Clicks,Cost,Conversions,Conv. value\nTest,1000,50,100,5,300\n"
        up = self.client.post(
            f"/api/campaign-optimization/reports?workspace_id={self.ws_id}",
            headers=self.headers,
            data={"platform": "Google Ads", "period": "Jan 2026"},
            files={"file": ("roi_check.csv", csv_bytes, "text/csv")},
        )
        self.assertEqual(up.status_code, 201, up.text)
        body = up.json()
        self.assertEqual(body["data_source"], "imported_report")
        self.assertFalse(body["is_demo"])
        self.assertEqual(body["totals"]["roas"], 3.0)
        self.assertEqual(body["totals"]["roi"], 200.0)


if __name__ == "__main__":
    unittest.main()
