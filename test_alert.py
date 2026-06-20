import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from panini_monitor.config import Settings  # noqa: E402
from panini_monitor.models import Publication  # noqa: E402
from panini_monitor.telegram import TelegramNotifier  # noqa: E402


def main() -> None:
    settings = Settings.from_env()
    notifier = TelegramNotifier(
        settings.telegram_bot_token,
        settings.telegram_chat_id,
        settings.request_timeout_seconds,
    )
    notifier.send_publication(
        Publication(
            id="TEST",
            seller_id="test",
            title="Prueba de Panini Monitor",
            price=Decimal("0"),
            currency_id="ARS",
            permalink="https://www.mercadolibre.com.ar/tienda/panini",
        )
    )
    print("Alerta de prueba enviada correctamente")


if __name__ == "__main__":
    main()
