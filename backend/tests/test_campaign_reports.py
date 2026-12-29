import io
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import User, Workspace


def _make_xlsx_bytes(rows: list[list[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


class CampaignReportsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._db_path = os.path.join(cls._tmpdir.name, "test_campaign_reports.db")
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
            u1 = User(
                full_name="Owner One",
                email="owner1@example.com",
                password_hash=hash_password("Secret123!"),
                company_name="Acme Co",
            )
            u2 = User(
                full_name="Owner Two",
                email="owner2@example.com",
                password_hash=hash_password("Secret123!"),
                company_name="Other Co",
            )
            db.add_all([u1, u2])
            db.flush()
            ws1 = Workspace(owner_id=u1.id, name="Acme WS", business_name="Acme Co")
            ws2 = Workspace(owner_id=u2.id, name="Other WS", business_name="Other Co")
            db.add_all([ws1, ws2])
            db.commit()
            db.refresh(u1)
            db.refresh(u2)
            db.refresh(ws1)
            db.refresh(ws2)
            cls.ws1_id = ws1.id
            cls.ws2_id = ws2.id
            cls.headers1 = {"Authorization": f"Bearer {create_access_token(u1.id, u1.email)}"}
            cls.headers2 = {"Authorization": f"Bearer {create_access_token(u2.id, u2.email)}"}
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

    def _upload(self, filename: str, content: bytes, platform: str = "Google Ads", period: str = "Last 7 days", headers=None, ws_id=None):
        return self.client.post(
            f"/api/campaign-optimization/reports?workspace_id={ws_id or self.ws1_id}",
            headers=headers if headers is not None else self.headers1,
            data={"platform": platform, "period": period},
            files={"file": (filename, content, "application/octet-stream")},
        )

    def test_upload_small_google_ads_csv_with_metadata_and_totals(self):
        csv_bytes = (
            "Campaign report\n"
            "1 Dec 2026 - 7 Dec 2026\n"
            "Campaign status,Campaign,Currency code,Impr.,Clicks,Cost,Conversions,Conv. value\n"
            "Enabled,Brand Search,USD,1000,50,25.00,5,250.00\n"
            "--,Total: Campaigns,USD,1000,50,25.00,5,250.00\n"
            "Total: Account,,USD,1000,50,25.00,5,250.00\n"
        ).encode("utf-8")

        res = self._upload("google_ads_small.csv", csv_bytes)
        self.assertEqual(res.status_code, 201, res.text)
        body = res.json()
        self.assertEqual(body["currency"], "USD")
        self.assertEqual(len(body["campaigns"]), 1)
        self.assertEqual(body["campaigns"][0]["name"], "Brand Search")
        self.assertEqual(body["totals"]["impressions"], 1000.0)
        self.assertEqual(body["totals"]["clicks"], 50.0)
        self.assertEqual(body["totals"]["spend"], 25.0)
        self.assertEqual(body["totals"]["roas"], 10.0)

    def test_upload_google_ads_utf16_tsv_and_alternate_columns(self):
        tsv_text = (
            "Campaign name\tImpr.\tInteractions\tCost (USD)\tAll conv.\tAll conv. value\n"
            "PMax Shopping\t2000\t10\t50.00\t0\t0\n"
        )
        res = self._upload("pmax_report.csv", tsv_text.encode("utf-16"))
        self.assertEqual(res.status_code, 201, res.text)
        body = res.json()
        self.assertEqual(body["currency"], "USD")
        self.assertEqual(body["totals"]["clicks"], 10.0)
        self.assertEqual(body["totals"]["spend"], 50.0)
        self.assertEqual(body["totals"]["conversions"], 0.0)
        issues = {r["issue"] for r in body["recommendations"]}
        self.assertIn("Spend without conversions", issues)
        self.assertIn("Low CTR", issues)

    def test_upload_small_google_ads_xlsx(self):
        xlsx_bytes = _make_xlsx_bytes([
            ["Campaign report"],
            ["Campaign", "Currency code", "Impr.", "Clicks", "Cost", "Conversions", "Conv. value"],
            ["Search Non-Brand", "EUR", 500, 25, 40.0, 2, 120.0],
            ["Total: Campaigns", "EUR", 500, 25, 40.0, 2, 120.0],
        ])
        res = self._upload("google_ads_small.xlsx", xlsx_bytes)
        self.assertEqual(res.status_code, 201, res.text)
        body = res.json()
        self.assertEqual(body["currency"], "EUR")
        self.assertEqual(len(body["campaigns"]), 1)
        self.assertEqual(body["totals"]["spend"], 40.0)
        self.assertEqual(body["totals"]["roas"], 3.0)

    def test_invalid_files_return_422_not_500(self):
        cases = [
            ("notes.txt", b"Campaign,Clicks\nA,10\n", "Only CSV, XLSX"),
            ("empty.csv", b"", "empty"),
            ("corrupt.xlsx", b"PK\x03\x04not-a-valid-xlsx", "corrupted or unreadable"),
            ("binary.csv", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "not a valid CSV"),
            ("negative.csv", b"Campaign,Clicks\nA,-5\n", "invalid or negative"),
            ("mixed_currency.csv", b"Campaign,Currency,Clicks,Cost\nA,USD,10,5\nB,EUR,10,5\n", "Mixed currencies"),
        ]
        for fname, payload, expected_substr in cases:
            with self.subTest(fname=fname):
                res = self._upload(fname, payload)
                self.assertEqual(res.status_code, 422, f"{fname}: {res.status_code} {res.text}")
                self.assertIn(expected_substr, res.json()["detail"])

    def test_missing_columns_and_no_rows_return_422(self):
        no_campaign = self._upload("no_campaign.csv", b"Impressions,Clicks,Cost\n100,10,5.0\n")
        self.assertEqual(no_campaign.status_code, 422)
        self.assertIn("campaign column", no_campaign.json()["detail"].lower())

        no_metrics = self._upload("no_metrics.csv", b"Campaign,Status\nBrand,Enabled\n")
        self.assertEqual(no_metrics.status_code, 422)
        self.assertIn("at least one metric", no_metrics.json()["detail"].lower())

        no_data_rows = self._upload("headers_only.csv", b"Campaign,Impressions,Clicks\n")
        self.assertEqual(no_data_rows.status_code, 422)
        self.assertIn("no campaign rows", no_data_rows.json()["detail"].lower())

    def test_reporting_period_validation(self):
        csv_bytes = b"Campaign,Impressions,Clicks,Cost\nBrand,100,5,10\n"

        for valid_period in ["", "Last 7 days", "2026-01-01 to 2026-01-31", "2026-01-15", "Q1 2026"]:
            with self.subTest(valid_period=valid_period):
                res = self._upload("valid_period.csv", csv_bytes, period=valid_period)
                self.assertEqual(res.status_code, 201, res.text)
                self.assertEqual(res.json()["period"], valid_period)

        for invalid_period in ["2026-02-20 to 2026-02-01", "2026-02-30", "x" * 81]:
            with self.subTest(invalid_period=invalid_period):
                res = self._upload("invalid_period.csv", csv_bytes, period=invalid_period)
                self.assertEqual(res.status_code, 422, res.text)
                self.assertIsInstance(res.json()["detail"], str)

    def test_auth_and_workspace_isolation(self):
        csv_bytes = b"Campaign,Impressions,Clicks,Cost\nIso,100,5,10\n"

        unauth = self.client.post(
            f"/api/campaign-optimization/reports?workspace_id={self.ws1_id}",
            data={"platform": "Google Ads", "period": ""},
            files={"file": ("iso.csv", csv_bytes, "text/csv")},
        )
        self.assertEqual(unauth.status_code, 401)

        cross_ws = self._upload("iso.csv", csv_bytes, headers=self.headers2, ws_id=self.ws1_id)
        self.assertEqual(cross_ws.status_code, 404)

        created = self._upload("iso.csv", csv_bytes, headers=self.headers1, ws_id=self.ws1_id)
        self.assertEqual(created.status_code, 201)
        report_id = created.json()["id"]

        cross_del = self.client.delete(
            f"/api/campaign-optimization/reports/{report_id}?workspace_id={self.ws1_id}",
            headers=self.headers2,
        )
        self.assertEqual(cross_del.status_code, 404)

        own_del = self.client.delete(
            f"/api/campaign-optimization/reports/{report_id}?workspace_id={self.ws1_id}",
            headers=self.headers1,
        )
        self.assertEqual(own_del.status_code, 204)

    def test_missing_openpyxl_returns_503_with_message_not_500(self):
        real_import = __import__

        def fake_import(name, *args, **kwargs):
            if name == "openpyxl":
                raise ImportError("No module named 'openpyxl'")
            return real_import(name, *args, **kwargs)

        xlsx_bytes = _make_xlsx_bytes([["Campaign", "Clicks"], ["Test", 10]])
        with patch("builtins.__import__", side_effect=fake_import):
            res = self._upload("missing_dep.xlsx", xlsx_bytes)
        self.assertEqual(res.status_code, 503, res.text)
        self.assertIn("openpyxl", res.json()["detail"])


if __name__ == "__main__":
    unittest.main()
