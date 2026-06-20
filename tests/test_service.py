import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from panini_monitor.models import Publication
from panini_monitor.service import MonitorService
from panini_monitor.storage import JsonStateStore


def publication(item_id: str) -> Publication:
    return Publication(item_id, "seller-1", "Album Panini", Decimal("29999"), "ARS", f"https://example/{item_id}")


class FakeClient:
    def __init__(self, items):
        self.items = items

    def get_publications(self, _seller_id):
        return self.items


class FakeNotifier:
    def __init__(self):
        self.sent = []

    def send_publication(self, item):
        self.sent.append(item)


def build_service(tmp_path: Path, items):
    notifier = FakeNotifier()
    store = JsonStateStore(tmp_path / "items.json")
    service = MonitorService(("seller-1",), FakeClient(items), store, notifier)
    return service, store, notifier


class MonitorServiceTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_first_run_creates_baseline_without_alerts(self):
        service, store, notifier = build_service(self.path, [publication("MLA1")])
        self.assertEqual(service.check_once(), 0)
        self.assertEqual(store.load(), {"MLA1"})
        self.assertEqual(notifier.sent, [])

    def test_new_publication_is_sent_only_once(self):
        service, store, notifier = build_service(self.path, [publication("MLA1")])
        store.save({"MLA0"})
        self.assertEqual(service.check_once(), 1)
        self.assertEqual(service.check_once(), 0)
        self.assertEqual([item.id for item in notifier.sent], ["MLA1"])

    def test_failed_notification_is_not_marked_as_seen(self):
        service, store, _notifier = build_service(self.path, [publication("MLA1")])
        store.save({"MLA0"})

        class FailingNotifier:
            def send_publication(self, _item):
                raise RuntimeError("Telegram unavailable")

        service.notifier = FailingNotifier()
        self.assertEqual(service.check_once(), 0)
        self.assertEqual(store.load(), {"MLA0"})


if __name__ == "__main__":
    unittest.main()
