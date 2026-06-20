import os
import unittest
from unittest.mock import patch

from panini_monitor.config import Settings


class SettingsTest(unittest.TestCase):
    def test_interval_must_meet_required_range(self):
        environment = {
            "TELEGRAM_BOT_TOKEN": "token",
            "TELEGRAM_CHAT_ID": "chat",
            "MELI_SELLER_IDS": "123",
            "CHECK_INTERVAL_SECONDS": "2",
        }
        with patch.dict(os.environ, environment, clear=True):
            with self.assertRaisesRegex(ValueError, "entre 5 y 15"):
                Settings.from_env()


if __name__ == "__main__":
    unittest.main()
