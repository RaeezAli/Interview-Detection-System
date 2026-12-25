import unittest
from unittest.mock import patch

from app import create_app


class AppTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"APP_ENV": "testing", "SECRET_KEY": "test-only"})
        self.client = self.app.test_client()

    def test_home(self):
        result = self.client.get("/")
        self.assertEqual(result.status_code, 200)
        self.assertIn(b"InterviewAI", result.data)

    def test_liveness(self):
        result = self.client.get("/api/v1/health")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["status"], "ok")

    def test_readiness_is_honest(self):
        result = self.client.get("/api/v1/readiness")
        self.assertEqual(result.status_code, 503)
        self.assertFalse(result.json["inference_ready"])

    def test_production_requires_secret(self):
        with patch.dict("os.environ", {"SECRET_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "SECRET_KEY"):
                create_app({"APP_ENV": "production"})

    def test_production_secure_cookie(self):
        app = create_app({"APP_ENV": "production", "SECRET_KEY": "test-only"})
        self.assertTrue(app.config["SESSION_COOKIE_SECURE"])
        self.assertFalse(app.config["DEBUG"])
