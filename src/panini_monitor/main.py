from __future__ import annotations

import logging
import signal
import time

from .config import Settings
from .mercadolibre import MercadoLibreClient
from .public_store import PublicStoreClient
from .service import MonitorService
from .storage import JsonStateStore
from .telegram import TelegramNotifier
from .target_monitor import (
    AvailabilityStateStore,
    TargetAvailabilityClient,
    TargetMonitorService,
)
from .activity_monitor import (
    ActivityStateStore,
    SellerActivityClient,
    SellerActivityService,
)


def run() -> None:
    settings = Settings.from_env()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)
    running = True

    def stop(_signum: int, _frame: object) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    notifier = TelegramNotifier(
        settings.telegram_bot_token,
        settings.telegram_chat_id,
        settings.request_timeout_seconds,
    )
    general_service = MonitorService(
        seller_ids=settings.seller_ids,
        client=MercadoLibreClient(
            settings.request_timeout_seconds,
            settings.meli_access_token,
        ),
        store=JsonStateStore(settings.state_file),
        notifier=notifier,
        official_store_ids=settings.official_store_ids,
        store_urls=settings.store_urls,
        public_store_client=PublicStoreClient(settings.request_timeout_seconds),
    )
    target_service = None
    if settings.target_product_url and settings.target_seller_id:
        target_service = TargetMonitorService(
            url=settings.target_product_url,
            seller_id=settings.target_seller_id,
            item_ids=settings.target_item_ids,
            title=settings.target_title,
            client=TargetAvailabilityClient(settings.request_timeout_seconds),
            store=AvailabilityStateStore(settings.target_state_file),
            notifier=notifier,
        )
    activity_service = None
    if settings.activity_seller_id:
        if not settings.store_urls:
            raise ValueError("ACTIVITY_SELLER_ID requiere MELI_STORE_URLS")
        activity_service = SellerActivityService(
            store_url=settings.store_urls[0],
            seller_id=settings.activity_seller_id,
            missing_confirmations=settings.activity_missing_confirmations,
            client=SellerActivityClient(settings.request_timeout_seconds),
            store=ActivityStateStore(settings.activity_state_file),
            notifier=notifier,
        )
    logger.info(
        "Monitor iniciado para %d vendedor(es), intervalo %.0f segundos",
        1 if (activity_service or target_service) else (
            len(settings.seller_ids)
            + len(settings.official_store_ids)
            + len(settings.store_urls)
        ),
        settings.check_interval_seconds,
    )
    while running:
        started = time.monotonic()
        try:
            if activity_service:
                activity_service.check_once()
            elif target_service:
                target_service.check_once()
            else:
                general_service.check_once()
        except Exception:
            logger.exception("Fallo temporal durante la comprobacion")
        remaining = settings.check_interval_seconds - (time.monotonic() - started)
        if remaining > 0:
            time.sleep(remaining)
    logger.info("Monitor detenido")


if __name__ == "__main__":
    run()
