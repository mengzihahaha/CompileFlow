import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import HTTPException

from auth import require_access_token
from config import settings


class AuthTests(unittest.TestCase):
    def test_mock_provider_needs_no_token(self):
        with patch.object(settings, "llm_provider", "mock"):
            self.assertIsNone(require_access_token(None))

    def test_deepseek_without_configured_token_is_open(self):
        with patch.object(settings, "llm_provider", "deepseek"), patch.object(
            settings, "app_access_token", ""
        ):
            self.assertIsNone(require_access_token(None))

    def test_deepseek_rejects_wrong_token(self):
        with patch.object(settings, "llm_provider", "deepseek"), patch.object(
            settings, "app_access_token", "secret"
        ):
            with self.assertRaises(HTTPException) as raised:
                require_access_token("wrong")
            self.assertEqual(raised.exception.status_code, 401)
            self.assertIsNone(require_access_token("secret"))


if __name__ == "__main__":
    unittest.main()
