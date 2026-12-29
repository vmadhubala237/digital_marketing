import os
import re
import tempfile
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import User, Workspace, WorkspaceSetting


class AdvancedContentStudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._db_path = os.path.join(cls._tmpdir.name, "test_content_studio.db")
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
            u = User(full_name="Creator", email="creator@example.com", password_hash=hash_password("Pass1234!"))
            db.add(u)
            db.flush()
            ws = Workspace(owner_id=u.id, name="Content WS", business_name="GlowLabs")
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

    def test_catalog_exposes_platforms_languages_tones_and_dynamic_fields(self):
        res = self.client.get("/api/content/catalog")
        self.assertEqual(res.status_code, 200, res.text)
        cat = res.json()
        self.assertEqual(len(cat["platforms"]), 8)
        self.assertEqual(cat["languages"], ["English", "Tanglish", "Tamil"])
        self.assertEqual(len(cat["tones"]), 15)
        self.assertEqual(cat["variation_counts"], [1, 2, 3, 5])
        self.assertIn("Reels Script", cat["content_types_by_platform"]["Instagram"])
        self.assertIn("Responsive Search Ad Copy", cat["content_types_by_platform"]["Search Ads"])
        self.assertIn("Reels Script", cat["dynamic_fields"]["Instagram"])

    def test_instagram_scripts_carousels_captions_and_search_ads_formats(self):
        # Reels Script
        reels = self.client.post(
            f"/api/content/generate?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "product_service": "GlowLabs Serum",
                "platform": "Instagram",
                "content_type": "Reels Script",
                "language": "English",
                "brand_tone": "Creative",
                "variations_count": 3,
                "extra_fields": {"video_duration": "30s", "hook_style": "Question Hook", "cta": "Tap link in bio"},
            },
        )
        self.assertEqual(reels.status_code, 200, reels.text)
        r_body = reels.json()
        self.assertEqual(len(r_body["variations"]), 3)
        s0 = r_body["structured_variations"][0]
        self.assertEqual(s0["format"], "script")
        self.assertIn("opening_hook", s0)
        self.assertGreaterEqual(len(s0["scenes"]), 3)
        self.assertEqual(s0["cta"], "Tap link in bio")

        # Carousel Content with slide count
        car = self.client.post(
            f"/api/content/generate?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "product_service": "GlowLabs Serum",
                "platform": "Instagram",
                "content_type": "Carousel Content",
                "language": "English",
                "brand_tone": "Educational",
                "variations_count": 2,
                "extra_fields": {"slide_count": "5", "topic": "Skincare routine"},
            },
        )
        self.assertEqual(car.status_code, 200, car.text)
        self.assertEqual(car.json()["structured_variations"][0]["format"], "carousel")
        self.assertEqual(len(car.json()["structured_variations"][0]["slides"]), 5)

        # Search Ads character limits enforced
        ads = self.client.post(
            f"/api/content/generate?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "product_service": "MarketMind Analytics Suite Pro",
                "platform": "Search Ads",
                "content_type": "Responsive Search Ad Copy",
                "target_audience": "Enterprise B2B Marketing Directors",
                "language": "English",
                "brand_tone": "Persuasive",
                "variations_count": 2,
            },
        )
        self.assertEqual(ads.status_code, 200, ads.text)
        ad_struct = ads.json()["structured_variations"][0]
        self.assertEqual(ad_struct["format"], "search_ads")
        for h in ad_struct["headlines"]:
            self.assertLessEqual(h["chars"], 30)
        for d in ad_struct["descriptions"]:
            self.assertLessEqual(d["chars"], 90)

    def test_languages_english_tanglish_tamil_and_validation(self):
        # Tanglish
        tg = self.client.post(
            f"/api/content/generate?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "product_service": "GlowLabs",
                "platform": "Instagram",
                "content_type": "Caption",
                "language": "Tanglish",
                "brand_tone": "Friendly",
                "variations_count": 2,
            },
        )
        self.assertEqual(tg.status_code, 200, tg.text)
        self.assertEqual(tg.json()["language"], "Tanglish")
        self.assertRegex(tg.json()["primary"].lower(), r"(pannunga|poganumaa|kondu|ippo|enna|ungal)")

        # Tamil script
        ta = self.client.post(
            f"/api/content/generate?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "product_service": "GlowLabs",
                "platform": "Instagram",
                "content_type": "Caption",
                "language": "Tamil",
                "brand_tone": "Inspirational",
                "variations_count": 2,
            },
        )
        self.assertEqual(ta.status_code, 200, ta.text)
        self.assertEqual(ta.json()["language"], "Tamil")
        self.assertTrue(bool(re.search(r"[\u0B80-\u0BFF]", ta.json()["primary"])))

        # Unsupported language -> 422
        bad_lang = self.client.post(
            f"/api/content/generate?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "product_service": "GlowLabs",
                "platform": "Instagram",
                "content_type": "Caption",
                "language": "French",
            },
        )
        self.assertEqual(bad_lang.status_code, 422)

        # Mismatched platform & content type -> 422
        bad_type = self.client.post(
            f"/api/content/generate?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "product_service": "GlowLabs",
                "platform": "Instagram",
                "content_type": "Responsive Search Ad Copy",
                "language": "English",
            },
        )
        self.assertEqual(bad_type.status_code, 422)

    def test_save_and_export_content(self):
        gen = self.client.post(
            f"/api/content/generate?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "product_service": "GlowLabs",
                "platform": "Email",
                "content_type": "Promotional Email",
                "language": "English",
                "brand_tone": "Luxury / Premium",
                "secondary_tones": ["Minimalist", "Bold"],
                "variations_count": 5,
            },
        )
        self.assertEqual(gen.status_code, 200, gen.text)
        data = gen.json()
        self.assertEqual(len(data["variations"]), 5)

        saved = self.client.post(
            f"/api/content?workspace_id={self.ws_id}",
            headers=self.headers,
            json={
                "title": data["title"],
                "platform": "Email",
                "content_type": "Promotional Email",
                "language": "English",
                "brand_tone": "Luxury / Premium",
                "body": data["primary"],
                "variations": data["variations"],
                "structured_variations": data["structured_variations"],
                "hashtags": data["hashtags"],
                "status": "Ready",
            },
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        cid = saved.json()["id"]

        exp = self.client.get(f"/api/content/{cid}/export?workspace_id={self.ws_id}&format=md", headers=self.headers)
        self.assertEqual(exp.status_code, 200)
        self.assertIn("Promotional Email", exp.text)


if __name__ == "__main__":
    unittest.main()
