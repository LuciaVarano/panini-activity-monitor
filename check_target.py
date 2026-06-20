import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from panini_monitor.config import Settings  # noqa: E402
from panini_monitor.target_monitor import TargetAvailabilityClient  # noqa: E402


def main() -> None:
    settings = Settings.from_env()
    if not settings.target_product_url or not settings.target_seller_id:
        raise SystemExit("Faltan TARGET_PRODUCT_URL y TARGET_SELLER_ID en .env")
    result = TargetAvailabilityClient(settings.request_timeout_seconds).check(
        settings.target_product_url,
        settings.target_seller_id,
        settings.target_item_ids,
    )
    print("Estado:", "DISPONIBLE" if result.available else "NO DISPONIBLE")
    print("Item seleccionado:", result.selected_item_id or "no identificado")


if __name__ == "__main__":
    main()
