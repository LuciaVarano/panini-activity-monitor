import tempfile
import unittest
from pathlib import Path

from panini_monitor.target_monitor import (
    AvailabilityResult,
    AvailabilityStateStore,
    TargetAvailabilityClient,
    TargetMonitorService,
)


class TargetParserTest(unittest.TestCase):
    def test_detects_selected_available_offer(self):
        source = '''
        <script>melidata("add","event_data",{"item_id":"MLA3174275146","seller_id":179589170,"available_quantity":5});melidata("send","view",{});</script>
        Comprar ahora
        '''
        client = TargetAvailabilityClient()
        client._get = lambda _url: source
        result = client.check("https://example", "179589170", ("MLA3174275146",))
        self.assertTrue(result.available)

    def test_rejects_another_seller(self):
        source = '''
        <script>melidata("add","event_data",{"item_id":"MLA3174275146","seller_id":999,"available_quantity":5});melidata("send","view",{});</script>
        Comprar ahora
        '''
        client = TargetAvailabilityClient()
        client._get = lambda _url: source
        result = client.check("https://example", "179589170", ("MLA3174275146",))
        self.assertFalse(result.available)


class TargetServiceTest(unittest.TestCase):
    def test_alerts_again_after_product_becomes_unavailable(self):
        class Client:
            available = True

            def check(self, *_args):
                return AvailabilityResult(self.available, "MLA3174275146")

        class Notifier:
            def __init__(self):
                self.sent = 0

            def send_publication(self, _publication):
                self.sent += 1

        with tempfile.TemporaryDirectory() as directory:
            client = Client()
            notifier = Notifier()
            service = TargetMonitorService(
                "url", "179589170", ("MLA3174275146",), "target", client,
                AvailabilityStateStore(Path(directory) / "state.json"), notifier,
            )
            self.assertTrue(service.check_once())
            self.assertFalse(service.check_once())
            client.available = False
            self.assertFalse(service.check_once())
            client.available = True
            self.assertTrue(service.check_once())
            self.assertEqual(notifier.sent, 2)


if __name__ == "__main__":
    unittest.main()
