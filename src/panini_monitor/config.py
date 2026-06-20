from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def load_env_file(path: Path = Path(".env")) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    telegram_chat_id: str
    seller_ids: tuple[str, ...]
    official_store_ids: tuple[str, ...]
    store_urls: tuple[str, ...]
    target_product_url: str | None = None
    target_seller_id: str | None = None
    target_item_ids: tuple[str, ...] = ()
    target_title: str = "Producto PANINI monitoreado"
    target_state_file: Path = Path("data/target_state.json")
    activity_seller_id: str | None = None
    activity_state_file: Path = Path("data/seller_activity.json")
    activity_missing_confirmations: int = 2
    meli_access_token: str | None = None
    check_interval_seconds: float = 10.0
    request_timeout_seconds: float = 10.0
    state_file: Path = Path("data/seen_items.json")
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> "Settings":
        load_env_file()
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
        seller_ids = tuple(
            value.strip()
            for value in os.getenv("MELI_SELLER_IDS", "").split(",")
            if value.strip()
        )
        official_store_ids = tuple(
            value.strip()
            for value in os.getenv("MELI_OFFICIAL_STORE_IDS", "").split(",")
            if value.strip()
        )
        store_urls = tuple(
            value.strip()
            for value in os.getenv("MELI_STORE_URLS", "").split(",")
            if value.strip()
        )
        target_product_url = os.getenv("TARGET_PRODUCT_URL", "").strip() or None
        target_seller_id = os.getenv("TARGET_SELLER_ID", "").strip() or None
        target_item_ids = tuple(
            value.strip().upper().replace("-", "")
            for value in os.getenv("TARGET_ITEM_IDS", "").split(",")
            if value.strip()
        )

        missing = []
        if not token:
            missing.append("TELEGRAM_BOT_TOKEN")
        if not chat_id:
            missing.append("TELEGRAM_CHAT_ID")
        if target_product_url and not target_seller_id:
            missing.append("TARGET_SELLER_ID")
        if not target_product_url and not seller_ids and not official_store_ids and not store_urls:
            missing.append(
                "MELI_STORE_URLS, MELI_OFFICIAL_STORE_IDS o MELI_SELLER_IDS"
            )
        if missing:
            raise ValueError(f"Faltan variables de entorno: {', '.join(missing)}")

        interval = float(os.getenv("CHECK_INTERVAL_SECONDS", "10"))
        timeout = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "10"))
        if not 5 <= interval <= 15:
            raise ValueError("CHECK_INTERVAL_SECONDS debe estar entre 5 y 15")
        if timeout <= 0:
            raise ValueError("REQUEST_TIMEOUT_SECONDS debe ser mayor que 0")
        missing_confirmations = int(os.getenv("ACTIVITY_MISSING_CONFIRMATIONS", "2"))
        if missing_confirmations < 2:
            raise ValueError("ACTIVITY_MISSING_CONFIRMATIONS debe ser al menos 2")

        return cls(
            telegram_bot_token=token,
            telegram_chat_id=chat_id,
            seller_ids=seller_ids,
            official_store_ids=official_store_ids,
            store_urls=store_urls,
            target_product_url=target_product_url,
            target_seller_id=target_seller_id,
            target_item_ids=target_item_ids,
            target_title=os.getenv(
                "TARGET_TITLE", "Producto PANINI monitoreado"
            ).strip(),
            target_state_file=Path(
                os.getenv("TARGET_STATE_FILE", "data/target_state.json")
            ),
            activity_seller_id=os.getenv("ACTIVITY_SELLER_ID", "").strip() or None,
            activity_state_file=Path(
                os.getenv("ACTIVITY_STATE_FILE", "data/seller_activity.json")
            ),
            activity_missing_confirmations=missing_confirmations,
            meli_access_token=os.getenv("MELI_ACCESS_TOKEN", "").strip() or None,
            check_interval_seconds=interval,
            request_timeout_seconds=timeout,
            state_file=Path(os.getenv("STATE_FILE", "data/seen_items.json")),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        )
