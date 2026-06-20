import tempfile
import unittest
from pathlib import Path

from panini_monitor.activity_monitor import (
    ActivityStateStore,
    ItemState,
    SellerActivityService,
)


def item(item_id="MLA1", price="100", active=True):
    return ItemState(item_id, "Producto", f"https://example/{item_id}", price, active)


class Client:
    def __init__(self, items):
        self.items = items

    def active_items(self, *_args):
        return self.items


class Notifier:
    def __init__(self):
        self.events = []

    def send_activity(self, heading, publication, detail=""):
        self.events.append((heading, publication.id, detail))


class SellerActivityServiceTest(unittest.TestCase):
    def build(self, path, items):
        notifier = Notifier()
        client = Client(items)
        service = SellerActivityService(
            "url", "seller", 2, client,
            ActivityStateStore(path / "state.json"), notifier,
        )
        return service, client, notifier

    def test_first_run_is_baseline_then_new_item_alerts(self):
        with tempfile.TemporaryDirectory() as directory:
            service, client, notifier = self.build(Path(directory), {"MLA1": item()})
            self.assertEqual(service.check_once(), 0)
            client.items = {"MLA1": item(), "MLA2": item("MLA2")}
            self.assertEqual(service.check_once(), 1)
            self.assertEqual(notifier.events[0][0], "NUEVA PUBLICACION PANINI")

    def test_missing_item_needs_confirmation_and_reactivation_alerts(self):
        with tempfile.TemporaryDirectory() as directory:
            service, client, notifier = self.build(Path(directory), {"MLA1": item()})
            service.check_once()
            client.items = {}
            self.assertEqual(service.check_once(), 0)
            self.assertEqual(service.check_once(), 1)
            client.items = {"MLA1": item()}
            self.assertEqual(service.check_once(), 1)
            self.assertEqual(
                [event[0] for event in notifier.events],
                ["PUBLICACION PAUSADA O RETIRADA", "PUBLICACION REACTIVADA"],
            )

    def test_price_change_alerts_once(self):
        with tempfile.TemporaryDirectory() as directory:
            service, client, notifier = self.build(Path(directory), {"MLA1": item()})
            service.check_once()
            client.items = {"MLA1": item(price="120")}
            self.assertEqual(service.check_once(), 1)
            self.assertEqual(service.check_once(), 0)
            self.assertEqual(notifier.events[0][0], "PRECIO MODIFICADO")


if __name__ == "__main__":
    unittest.main()
