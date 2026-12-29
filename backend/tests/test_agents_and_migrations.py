import os
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import User, Workspace, WorkspaceSetting
from app.security import encrypt_secret
from app.services.agents import (
    AGENT_DEFINITIONS,
    build_execution_waves,
    run_multi_agent_workflow,
)
from app.services.ai_service import describe_ai_mode, generate_content_assets


class AgentsAndMigrationsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._db_path = os.path.join(cls._tmpdir.name, "test_agents.db")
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
            u = User(full_name="Agent Tester", email="agent_tester@example.com", password_hash=hash_password("Pass1234!"))
            db.add(u)
            db.flush()
            ws = Workspace(owner_id=u.id, name="Agent WS", business_name="Agent Biz", industry="SaaS")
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

    def test_alembic_migrations_upgrade_fresh_db(self):
        mig_path = os.path.join(self._tmpdir.name, "mig_fresh.db")
        cfg = Config("alembic.ini")
        cfg.set_main_option("sqlalchemy.url", f"sqlite:///{mig_path}")
        command.upgrade(cfg, "head")

        eng = create_engine(f"sqlite:///{mig_path}")
        try:
            tables = set(inspect(eng).get_table_names())
        finally:
            eng.dispose()

        for expected in ("users", "workspaces", "user_sessions", "revoked_tokens", "agent_runs", "campaign_reports"):
            self.assertIn(expected, tables)

    def test_dependency_waves_respect_dag(self):
        all_keys = [a["key"] for a in AGENT_DEFINITIONS]
        waves = build_execution_waves(all_keys)
        self.assertEqual(waves[0], ["orchestrator"])
        self.assertEqual(set(waves[1]), {"research", "audience", "analytics"})
        self.assertEqual(set(waves[2]), {"strategy", "prediction"})
        self.assertEqual(waves[3], ["content"])
        self.assertEqual(waves[4], ["optimization"])

    def test_eight_agent_workflow_and_human_approval(self):
        res = self.client.post(
            f"/api/agents/runs?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "user_request": "Launch B2B campaign strategy and optimize conversions",
                "objective": "Full Campaign Intelligence",
                "require_approval_gate": True,
                "run_in_background": False,
            },
        )
        self.assertEqual(res.status_code, 200, res.text)
        run = res.json()
        self.assertEqual(run["status"], "Waiting for Approval")
        self.assertEqual(len(run["tasks"]), 8)
        self.assertIn("execution_waves", run["final_output"])

        opt_task = next(t for t in run["tasks"] if t["agent_key"] == "optimization")
        self.assertEqual(opt_task["status"], "Waiting for Approval")
        self.assertFalse(opt_task["output_data"]["auto_applied"])

        # Approve optimization task -> run completes
        app_res = self.client.post(
            f"/api/agents/tasks/{opt_task['id']}/approve?workspace_id={self.ws_id}",
            headers=self.headers,
            json={"approved": True},
        )
        self.assertEqual(app_res.status_code, 200, app_res.text)
        self.assertEqual(app_res.json()["status"], "Completed")

    def test_rejection_marks_run_failed(self):
        res = self.client.post(
            f"/api/agents/runs?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "user_request": "Audit spend and propose cuts",
                "require_approval_gate": True,
            },
        )
        self.assertEqual(res.status_code, 200)
        run = res.json()
        opt_task = next(t for t in run["tasks"] if t["agent_key"] == "optimization")
        rej = self.client.post(
            f"/api/agents/tasks/{opt_task['id']}/approve?workspace_id={self.ws_id}",
            headers=self.headers,
            json={"approved": False, "note": "Keep existing budget split"},
        )
        self.assertEqual(rej.status_code, 200)
        self.assertEqual(rej.json()["status"], "Failed")

    def test_background_workflow_execution_and_polling(self):
        res = self.client.post(
            f"/api/agents/runs?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "user_request": "Run background intelligence workflow",
                "require_approval_gate": False,
                "run_in_background": True,
            },
        )
        self.assertEqual(res.status_code, 202, res.text)
        run_id = res.json()["id"]

        poll = self.client.get(f"/api/agents/runs/{run_id}?workspace_id={self.ws_id}", headers=self.headers)
        self.assertEqual(poll.status_code, 200, poll.text)
        self.assertEqual(poll.json()["status"], "Completed")
        self.assertEqual(len(poll.json()["tasks"]), 8)

    def test_transient_retry_and_timeout_recovery(self):
        db = self.TestingSessionLocal()
        try:
            ws = db.query(Workspace).filter(Workspace.id == self.ws_id).first()
            ws_s = db.query(WorkspaceSetting).filter(WorkspaceSetting.workspace_id == self.ws_id).first()
            calls = {"n": 0}
            from app.services import agents as agents_mod
            real_exec = agents_mod._execute_agent_from_snapshot

            def flaky_exec(agent_key, user_request, snapshot, shared_state):
                if agent_key == "research" and calls["n"] == 0:
                    calls["n"] += 1
                    raise RuntimeError("Transient error")
                return real_exec(agent_key, user_request, snapshot, shared_state)

            with patch("app.services.agents._execute_agent_from_snapshot", side_effect=flaky_exec):
                run = run_multi_agent_workflow(
                    db=db,
                    workspace=ws,
                    ws_settings=ws_s,
                    user_request="Test transient recovery",
                    selected_agents=["orchestrator", "research"],
                    require_approval_gate=False,
                    max_retries=1,
                )
            self.assertEqual(run.status, "Completed")
            res_task = next(t for t in run.tasks if t.agent_key == "research")
            self.assertEqual(res_task.input_context["attempts"], 2)

            # Timeout failure check
            def slow_exec(agent_key, user_request, snapshot, shared_state):
                if agent_key == "research":
                    time.sleep(0.25)
                return real_exec(agent_key, user_request, snapshot, shared_state)

            with patch("app.services.agents._execute_agent_from_snapshot", side_effect=slow_exec):
                failed_run = run_multi_agent_workflow(
                    db=db,
                    workspace=ws,
                    ws_settings=ws_s,
                    user_request="Test timeout failure",
                    selected_agents=["orchestrator", "research"],
                    require_approval_gate=False,
                    timeout_seconds=0.05,
                    max_retries=0,
                )
            self.assertEqual(failed_run.status, "Failed")
            failed_task = next(t for t in failed_run.tasks if t.agent_key == "research")
            self.assertEqual(failed_task.status, "Failed")
            self.assertIn("timed out", failed_task.error_message)
        finally:
            db.close()

    def test_llm_provider_modes_differentiation(self):
        # Local engine
        self.assertEqual(describe_ai_mode(None)["mode"], "local_engine")

        # OpenAI / Gemini / OpenAI-compatible modes (mocked httpx)
        for prov in ("openai", "gemini", "openai_compatible"):
            ws_s = WorkspaceSetting(
                workspace_id=self.ws_id,
                ai_provider=prov,
                ai_model="test-model",
                ai_api_key=encrypt_secret("sk-mock-key-1234"),
                ai_base_url="https://mock.local/v1" if prov == "openai_compatible" else "",
            )
            self.assertEqual(describe_ai_mode(ws_s)["mode"], f"live_llm:{prov}")

            mock_resp = MagicMock()
            if prov == "gemini":
                mock_resp.json.return_value = {
                    "candidates": [{"content": {"parts": [{"text": '{"title":"T","primary":"P","variations":["P"],"hashtags":["#ai"]}'}]}}]
                }
            else:
                mock_resp.json.return_value = {
                    "choices": [{"message": {"content": '{"title":"T","primary":"P","variations":["P"],"hashtags":["#ai"]}'}}]
                }
            mock_resp.raise_for_status.return_value = None

            mock_client = MagicMock()
            mock_client.__enter__.return_value.post.return_value = mock_resp

            with patch("app.services.ai_service.httpx.Client", return_value=mock_client):
                asset, mode = generate_content_assets({"product_service": "MM", "content_type": "Ad", "target_audience": "B2B"}, ws_s)
            self.assertEqual(mode, f"live_llm:{prov}")
            self.assertEqual(asset["primary"], "P")


if __name__ == "__main__":
    unittest.main()
