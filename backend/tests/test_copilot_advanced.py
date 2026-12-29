import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import (
    Campaign,
    CampaignMetric,
    CampaignReport,
    CampaignReportRecommendation,
    User,
    Workspace,
    WorkspaceSetting,
)
from app.security import encrypt_secret


class AdvancedCopilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._db_path = os.path.join(cls._tmpdir.name, "test_copilot.db")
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
            u1 = User(full_name="Owner One", email="owner1@example.com", password_hash=hash_password("Pass1234!"))
            u2 = User(full_name="Owner Two", email="owner2@example.com", password_hash=hash_password("Pass1234!"))
            db.add_all([u1, u2])
            db.flush()

            ws_empty = Workspace(owner_id=u1.id, name="Empty WS", business_name="BlankBrand", currency="USD")
            ws_data = Workspace(owner_id=u1.id, name="Active WS", business_name="PeakCommerce", industry="E-Commerce", currency="INR")
            ws_other = Workspace(owner_id=u2.id, name="Other WS", business_name="SecretCorp", currency="USD")
            db.add_all([ws_empty, ws_data, ws_other])
            db.flush()

            db.add_all([
                WorkspaceSetting(workspace_id=ws_empty.id, ai_provider="none"),
                WorkspaceSetting(workspace_id=ws_data.id, ai_provider="none"),
                WorkspaceSetting(workspace_id=ws_other.id, ai_provider="none"),
            ])

            c1 = Campaign(
                workspace_id=ws_data.id,
                name="Peak Search Brand",
                platform="Search Ads",
                objective="Conversions",
                status="Active",
                budget=50000,
                start_date="2026-02-01",
                end_date="2026-02-28",
                is_demo=False,
            )
            c2 = Campaign(
                workspace_id=ws_data.id,
                name="Insta High CPC Funnel",
                platform="Instagram",
                objective="Traffic",
                status="Active",
                budget=30000,
                start_date="2026-02-01",
                end_date="2026-02-28",
                is_demo=False,
            )
            db.add_all([c1, c2])
            db.flush()

            db.add_all([
                CampaignMetric(
                    campaign_id=c1.id,
                    workspace_id=ws_data.id,
                    date="2026-02-01",
                    impressions=20000,
                    clicks=1000,
                    conversions=80,
                    spend=10000.0,
                    revenue=45000.0,
                ),
                CampaignMetric(
                    campaign_id=c2.id,
                    workspace_id=ws_data.id,
                    date="2026-02-02",
                    impressions=10000,
                    clicks=100,
                    conversions=4,
                    spend=5000.0,
                    revenue=4000.0,
                ),
            ])

            rep_payload = {
                "currency": "INR",
                "totals": {
                    "spend": 15000.0,
                    "clicks": 1100,
                    "impressions": 30000,
                    "conversions": 84,
                    "revenue": 49000.0,
                    "ctr": 3.67,
                    "cpc": 13.64,
                    "roas": 3.27,
                    "roi": 226.67,
                },
                "campaigns": [{"name": "Peak Search Brand"}, {"name": "Insta High CPC Funnel"}],
            }
            report = CampaignReport(
                workspace_id=ws_data.id,
                filename="feb_google_ads.csv",
                file_format="CSV",
                file_size=1280,
                platform="Google Ads",
                period="2026-02-01 to 2026-02-15",
                result_json=json.dumps(rep_payload),
                ai_summary="Peak Search Brand achieved 4.5x ROAS while Insta High CPC Funnel spent INR 50.00/click.",
            )
            db.add(report)
            db.flush()
            db.add(
                CampaignReportRecommendation(
                    report_id=report.id,
                    workspace_id=ws_data.id,
                    campaign_name="Insta High CPC Funnel",
                    identified_issue="High CPC",
                    supporting_kpi_values={"cpc": 50.0, "clicks": 100, "spend": 5000.0},
                    explanation="Observed CPC is above workspace blend.",
                    recommended_action="Refine targeting and pause expensive placements.",
                    expected_impact="Potential reduction in cost per click.",
                    confidence_level="High (observed campaign report rows)",
                    priority="High",
                    supporting_evidence="100 clicks at INR 5000.00 spend",
                    approval_status="Pending",
                )
            )
            db.commit()

            cls.ws_empty_id = ws_empty.id
            cls.ws_data_id = ws_data.id
            cls.ws_other_id = ws_other.id
            cls.headers_u1 = {"Authorization": f"Bearer {create_access_token(u1.id, u1.email)}"}
            cls.headers_u2 = {"Authorization": f"Bearer {create_access_token(u2.id, u2.email)}"}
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

    def test_copilot_identity_and_knowledge_retrieval(self):
        cfg = self.client.get("/api/assistant/config")
        self.assertEqual(cfg.status_code, 200, cfg.text)
        data = cfg.json()
        self.assertEqual(data["name"], "MARKETMIND Copilot")
        self.assertEqual(data["subtitle"], "Your AI Marketing & Platform Intelligence Assistant")
        self.assertIn("MARKETMIND Copilot", data["greeting"])
        self.assertEqual(len(data["suggested_questions"]), 8)

        for query, expected_cat in [
            ("How does the eight-agent system work?", "agents"),
            ("What is the difference between ROAS and ROI?", "kpi"),
            ("Explain the proposed AWS deployment and Jenkins pipeline", "deployment"),
            ("How does the Ad Report Analyzer work?", "report_analyzer"),
        ]:
            kb = self.client.get(f"/api/assistant/knowledge?q={query}", headers=self.headers_u1)
            self.assertEqual(kb.status_code, 200, kb.text)
            chunks = kb.json()["chunks"]
            self.assertGreaterEqual(len(chunks), 1)
            cats = [c["category"] for c in chunks]
            self.assertIn(expected_cat, cats, f"Expected {expected_cat} in {cats} for query={query}")

    def test_platform_modules_agents_architecture_and_kpi_questions(self):
        prompts_expectations = [
            ("What is MARKETMIND AI and how does the architecture work?", ["FastAPI", "React 19", "SQLAlchemy"]),
            ("Explain all 14 platform modules.", ["Campaign Manager", "Ad Report Analyzer", "MARKETMIND Copilot"]),
            ("What does the Master Orchestrator and all eight AI agents do?", ["Master Orchestrator", "Optimization Agent", "Prediction Agent"]),
            ("What is the difference between ROAS and ROI?", ["ROAS", "ROI", "Revenue / Advertising Spend"]),
            ("Explain the proposed AWS deployment.", ["Proposed", "ECS Fargate", "Jenkins"]),
        ]
        for msg, expected_terms in prompts_expectations:
            res = self.client.post(
                f"/api/assistant/chat?workspace_id={self.ws_empty_id}",
                headers=self.headers_u1,
                json={"message": msg, "session_id": "tech-qa", "current_page": "/"},
            )
            self.assertEqual(res.status_code, 200, res.text)
            body = res.json()
            self.assertEqual(body["metadata"]["generation_mode"], "local_rag_engine")
            self.assertGreaterEqual(len(body["metadata"]["sources"]), 1)
            for term in expected_terms:
                self.assertIn(term, body["content"], f"Missing '{term}' for prompt '{msg}'")

    def test_workspace_grounded_queries_and_empty_workspace_honesty(self):
        # Empty workspace must not fabricate campaign numbers or reports
        empty_camp = self.client.post(
            f"/api/assistant/chat?workspace_id={self.ws_empty_id}",
            headers=self.headers_u1,
            json={"message": "Analyze my latest campaign.", "session_id": "empty-check"},
        )
        self.assertEqual(empty_camp.status_code, 200, empty_camp.text)
        self.assertIn("0 campaigns", empty_camp.json()["content"])

        empty_rep = self.client.post(
            f"/api/assistant/chat?workspace_id={self.ws_empty_id}",
            headers=self.headers_u1,
            json={"message": "Summarize my latest uploaded report.", "session_id": "empty-check"},
        )
        self.assertEqual(empty_rep.status_code, 200, empty_rep.text)
        self.assertIn("No uploaded ad reports", empty_rep.json()["content"])

        # Populated workspace must cite actual metrics and latest uploaded report
        roas_res = self.client.post(
            f"/api/assistant/chat?workspace_id={self.ws_data_id}",
            headers=self.headers_u1,
            json={"message": "Which campaign has the highest ROAS?", "session_id": "ws-insights"},
        )
        self.assertEqual(roas_res.status_code, 200, roas_res.text)
        self.assertIn("Peak Search Brand", roas_res.json()["content"])
        self.assertIn("4.5x", roas_res.json()["content"])

        cpc_res = self.client.post(
            f"/api/assistant/chat?workspace_id={self.ws_data_id}",
            headers=self.headers_u1,
            json={"message": "Which campaign has the highest CPC?", "session_id": "ws-insights"},
        )
        self.assertEqual(cpc_res.status_code, 200, cpc_res.text)
        self.assertIn("Insta High CPC Funnel", cpc_res.json()["content"])
        self.assertIn("50.00", cpc_res.json()["content"])

        cmp_res = self.client.post(
            f"/api/assistant/chat?workspace_id={self.ws_data_id}",
            headers=self.headers_u1,
            json={"message": "Compare my campaigns", "session_id": "ws-insights"},
        )
        self.assertEqual(cmp_res.status_code, 200, cmp_res.text)
        self.assertIn("| Peak Search Brand |", cmp_res.json()["content"])
        self.assertIn("| Insta High CPC Funnel |", cmp_res.json()["content"])

        rep_res = self.client.post(
            f"/api/assistant/chat?workspace_id={self.ws_data_id}",
            headers=self.headers_u1,
            json={"message": "Summarize my latest uploaded report", "session_id": "ws-insights"},
        )
        self.assertEqual(rep_res.status_code, 200, rep_res.text)
        self.assertIn("feb_google_ads.csv", rep_res.json()["content"])
        self.assertIn("1 pending human review", rep_res.json()["content"])

    def test_sessions_history_clear_and_workspace_isolation(self):
        s1 = self.client.post(
            f"/api/assistant/chat?workspace_id={self.ws_data_id}",
            headers=self.headers_u1,
            json={"message": "Analyze my latest campaign.", "session_id": "alpha-session"},
        )
        self.assertEqual(s1.status_code, 200, s1.text)
        s2 = self.client.post(
            f"/api/assistant/chat?workspace_id={self.ws_data_id}",
            headers=self.headers_u1,
            json={"message": "How can I improve my ROAS?", "session_id": "beta-session"},
        )
        self.assertEqual(s2.status_code, 200, s2.text)

        sessions = self.client.get(f"/api/assistant/sessions?workspace_id={self.ws_data_id}", headers=self.headers_u1)
        self.assertEqual(sessions.status_code, 200, sessions.text)
        sids = [item["session_id"] for item in sessions.json()]
        self.assertIn("alpha-session", sids)
        self.assertIn("beta-session", sids)

        hist_alpha = self.client.get(
            f"/api/assistant/history?workspace_id={self.ws_data_id}&session_id=alpha-session",
            headers=self.headers_u1,
        )
        self.assertEqual(hist_alpha.status_code, 200)
        self.assertEqual(len(hist_alpha.json()), 2)

        # Deleting alpha-session must preserve beta-session
        clr = self.client.delete(
            f"/api/assistant/history?workspace_id={self.ws_data_id}&session_id=alpha-session",
            headers=self.headers_u1,
        )
        self.assertEqual(clr.status_code, 200)
        hist_alpha_after = self.client.get(
            f"/api/assistant/history?workspace_id={self.ws_data_id}&session_id=alpha-session",
            headers=self.headers_u1,
        )
        self.assertEqual(len(hist_alpha_after.json()), 0)
        hist_beta = self.client.get(
            f"/api/assistant/history?workspace_id={self.ws_data_id}&session_id=beta-session",
            headers=self.headers_u1,
        )
        self.assertGreaterEqual(len(hist_beta.json()), 2)

        # Workspace isolation: user 2 cannot access user 1 workspace chat/sessions/history
        self.assertEqual(
            self.client.get(f"/api/assistant/sessions?workspace_id={self.ws_data_id}", headers=self.headers_u2).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                f"/api/assistant/chat?workspace_id={self.ws_data_id}",
                headers=self.headers_u2,
                json={"message": "Compare my campaigns"},
            ).status_code,
            404,
        )

    def test_llm_provider_failure_graceful_fallback(self):
        # Configure a dummy encrypted OpenAI API key on ws_empty temporarily
        db = self.TestingSessionLocal()
        try:
            ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == self.ws_empty_id).first()
            ws_s.ai_provider = "openai"
            ws_s.ai_model = "gpt-4o-mini"
            ws_s.ai_api_key = encrypt_secret("sk-invalid-test-key-fallback")
            db.commit()
        finally:
            db.close()

        try:
            with patch("app.services.copilot_service.call_external_llm", return_value=None) as mocked_llm:
                res = self.client.post(
                    f"/api/assistant/chat?workspace_id={self.ws_empty_id}",
                    headers=self.headers_u1,
                    json={"message": "How do I upload a campaign report?", "session_id": "llm-fallback"},
                )
                self.assertEqual(res.status_code, 200, res.text)
                mocked_llm.assert_called_once()
                self.assertEqual(res.json()["metadata"]["generation_mode"], "local_rag_engine")
                self.assertIn("Ad Report Analyzer", res.json()["content"])
        finally:
            db = self.TestingSessionLocal()
            try:
                ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == self.ws_empty_id).first()
                ws_s.ai_provider = "none"
                ws_s.ai_api_key = ""
                db.commit()
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
