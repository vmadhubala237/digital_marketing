import io
import json
import os
import tempfile
import unittest

from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import TeamMember, User, Workspace, WorkspaceSetting


def _make_tabular_pdf(lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 760
    for line in lines:
        c.drawString(40, y, line)
        y -= 18
    c.save()
    return buf.getvalue()


class AdvancedReportAnalyzerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._db_path = os.path.join(cls._tmpdir.name, "test_adv_reports.db")
        cls.engine = create_engine(f"sqlite:///{cls._db_path}", connect_args={"check_same_thread": False})

        @event.listens_for(cls.engine, "connect")
        def _fk(dbapi_connection, _):
            cur = dbapi_connection.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        cls.TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        Base.metadata.create_all(bind=cls.engine)

        db = cls.TestingSessionLocal()
        try:
            owner = User(full_name="Lead", email="adv_owner@example.com", password_hash=hash_password("Pass1234!"))
            outsider = User(full_name="Other", email="adv_other@example.com", password_hash=hash_password("Pass1234!"))
            db.add_all([owner, outsider])
            db.flush()
            ws = Workspace(owner_id=owner.id, name="Adv WS", business_name="Adv Brand", industry="SaaS")
            ws2 = Workspace(owner_id=outsider.id, name="Other WS", business_name="Other Brand")
            db.add_all([ws, ws2])
            db.flush()
            db.add_all([
                WorkspaceSetting(workspace_id=ws.id, ai_provider="none"),
                WorkspaceSetting(workspace_id=ws2.id, ai_provider="none"),
                TeamMember(workspace_id=ws.id, name="Lead", email=owner.email, role="Admin", status="Active"),
            ])
            db.commit()
            cls.ws_id = ws.id
            cls.h_owner = {"Authorization": f"Bearer {create_access_token(owner.id, owner.email)}"}
            cls.h_other = {"Authorization": f"Bearer {create_access_token(outsider.id, outsider.email)}"}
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

    def test_preview_manual_mapping_ai_recommendations_approval_and_exports(self):
        # 1. CSV with non-standard headers requiring manual column mapping
        custom_csv = (
            "Ad Initiative,Channel,Budget Spent,Ad Views,Visits,Orders,Sales Revenue,Reporting Date\n"
            "Instagram Product Awareness,Instagram,1850.00,10000,100,2,1200.00,2026-01-05\n"
            "Search High Intent,Search Ads,500.00,5000,250,25,2500.00,2026-01-06\n"
        ).encode("utf-8")

        prev = self.client.post(
            f"/api/campaign-optimization/reports/preview?workspace_id={self.ws_id}",
            headers=self.h_owner,
            files={"file": ("custom_ads.csv", custom_csv, "text/csv")},
        )
        self.assertEqual(prev.status_code, 200, prev.text)
        self.assertFalse(prev.json()["mapping_valid"])
        self.assertEqual(prev.json()["file_format"], "CSV")

        mapping = {
            "campaign": "Ad Initiative",
            "platform": "Channel",
            "spend": "Budget Spent",
            "impressions": "Ad Views",
            "clicks": "Visits",
            "conversions": "Orders",
            "value": "Sales Revenue",
            "date": "Reporting Date",
        }
        up = self.client.post(
            f"/api/campaign-optimization/reports?workspace_id={self.ws_id}",
            headers=self.h_owner,
            data={
                "platform": "Instagram",
                "period": "2026-01-01 to 2026-01-31",
                "column_mapping": json.dumps(mapping),
                "run_ai_agents": "true",
            },
            files={"file": ("custom_ads.csv", custom_csv, "text/csv")},
        )
        self.assertEqual(up.status_code, 201, up.text)
        report = up.json()
        self.assertIsNotNone(report["agent_run_id"])
        self.assertEqual(len(report["campaigns"]), 2)
        self.assertAlmostEqual(report["campaigns"][0]["cpc"], 18.5)
        self.assertGreater(len(report["detailed_recommendations"]), 0)

        # Verify recommendation references actual report KPIs (e.g. CPC 18.50)
        high_cpc = next(
            (r for r in report["detailed_recommendations"] if r["identified_issue"] == "High CPC"),
            None,
        )
        self.assertIsNotNone(high_cpc)
        self.assertEqual(high_cpc["supporting_kpi_values"]["cpc"], 18.5)
        self.assertEqual(high_cpc["approval_status"], "Pending")

        # Approve, edit notes & actual outcome
        rec_id = high_cpc["id"]
        upd = self.client.put(
            f"/api/campaign-optimization/reports/{report['id']}/recommendations/{rec_id}?workspace_id={self.ws_id}",
            headers=self.h_owner,
            json={
                "approval_status": "Approved",
                "implementation_status": "Implemented",
                "notes": "Tested 2 new Reels hooks manually in Ads Manager.",
                "actual_outcome": "CPC dropped from 18.50 to 12.40 over 7 days.",
            },
        )
        self.assertEqual(upd.status_code, 200, upd.text)
        self.assertEqual(upd.json()["approval_status"], "Approved")
        self.assertEqual(upd.json()["actual_outcome"], "CPC dropped from 18.50 to 12.40 over 7 days.")

        # Export PDF & CSV
        pdf = self.client.get(
            f"/api/campaign-optimization/reports/{report['id']}/download/pdf?workspace_id={self.ws_id}",
            headers=self.h_owner,
        )
        self.assertEqual(pdf.status_code, 200)
        self.assertTrue(pdf.content.startswith(b"%PDF-"))

        csv_dl = self.client.get(
            f"/api/campaign-optimization/reports/{report['id']}/download/csv?workspace_id={self.ws_id}",
            headers=self.h_owner,
        )
        self.assertEqual(csv_dl.status_code, 200)
        self.assertIn("Instagram Product Awareness", csv_dl.text)

        # Workspace isolation: outsider cannot read or update recommendations
        self.assertEqual(
            self.client.get(
                f"/api/campaign-optimization/reports/{report['id']}?workspace_id={self.ws_id}",
                headers=self.h_other,
            ).status_code,
            404,
        )

    def test_tabular_pdf_upload_and_unstructured_pdf_rejection(self):
        pdf_bytes = _make_tabular_pdf([
            "Campaign | Impressions | Clicks | Cost | Conversions | Conv. value",
            "PDF Brand Search | 2000 | 100 | 50.00 | 5 | 250.00",
        ])
        res = self.client.post(
            f"/api/campaign-optimization/reports?workspace_id={self.ws_id}",
            headers=self.h_owner,
            data={"platform": "Google Ads", "period": "Jan 2026"},
            files={"file": ("tabular_report.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()["file_format"], "PDF")
        self.assertEqual(res.json()["totals"]["roas"], 5.0)

        # Unstructured prose PDF rejected cleanly with 422
        prose_pdf = _make_tabular_pdf(["This is just an unstructured paragraph without any campaign table."])
        bad = self.client.post(
            f"/api/campaign-optimization/reports?workspace_id={self.ws_id}",
            headers=self.h_owner,
            data={"platform": "Google Ads", "period": "Jan 2026"},
            files={"file": ("prose.pdf", prose_pdf, "application/pdf")},
        )
        self.assertEqual(bad.status_code, 422)

    def test_compare_uploaded_reports(self):
        c1 = self.client.post(
            f"/api/campaign-optimization/reports?workspace_id={self.ws_id}",
            headers=self.h_owner,
            data={"platform": "Google Ads", "period": "Week 1"},
            files={"file": ("w1.csv", b"Campaign,Impressions,Clicks,Cost\nA,1000,50,100\n", "text/csv")},
        ).json()["id"]
        c2 = self.client.post(
            f"/api/campaign-optimization/reports?workspace_id={self.ws_id}",
            headers=self.h_owner,
            data={"platform": "Google Ads", "period": "Week 2"},
            files={"file": ("w2.csv", b"Campaign,Impressions,Clicks,Cost\nA,2000,120,180\n", "text/csv")},
        ).json()["id"]
        cmp_res = self.client.get(
            f"/api/campaign-optimization/reports/compare?workspace_id={self.ws_id}&ids={c1},{c2}",
            headers=self.h_owner,
        )
        self.assertEqual(cmp_res.status_code, 200, cmp_res.text)
        self.assertEqual(len(cmp_res.json()), 2)


if __name__ == "__main__":
    unittest.main()
