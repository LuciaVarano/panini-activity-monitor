from __future__ import annotations

import html
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .models import Publication
from .telegram import TelegramNotifier


@dataclass(frozen=True)
class AvailabilityResult:
    available: bool
    selected_item_id: str | None = None


class TargetAvailabilityClient:
    EVENT_PATTERN = re.compile(
        r'melidata\("add","event_data",(\{.*?\})\);melidata\("send"',
        re.DOTALL,
    )
    BUY_MARKERS = (
        "comprar ahora",
        "agregar al carrito",
        "stock disponible",
    )
    UNAVAILABLE_MARKERS = (
        "publicacion pausada",
        "publicacion finalizada",
        "este producto no esta disponible",
        "producto no disponible",
        "sin stock",
    )

    def __init__(self, timeout: float = 10.0):
        self.timeout = timeout

    def check(
        self,
        url: str,
        seller_id: str,
        item_ids: tuple[str, ...],
    ) -> AvailabilityResult:
        source = self._get(url)
        decoded = html.unescape(source.replace("\\/", "/"))
        normalized = decoded.upper().replace("-", "")
        text = self._normalize_text(decoded)
        event = self._event_data(decoded)

        selected_item = str(event.get("item_id", "")).upper().replace("-", "") or None
        selected_seller = str(event.get("seller_id", "")) or None
        seller_matches = selected_seller == seller_id
        if not selected_seller:
            seller_matches = bool(
                re.search(rf'["\']seller_id["\']\s*:\s*["\']?{re.escape(seller_id)}', decoded)
            )

        item_matches = not item_ids or any(item_id in normalized for item_id in item_ids)
        if selected_item and item_ids:
            item_matches = selected_item in item_ids or item_matches

        explicit_quantity = event.get("available_quantity")
        if isinstance(explicit_quantity, (int, float)):
            available = explicit_quantity > 0
        else:
            has_buy_action = any(marker in text for marker in self.BUY_MARKERS)
            is_unavailable = any(marker in text for marker in self.UNAVAILABLE_MARKERS)
            available = has_buy_action and not is_unavailable

        return AvailabilityResult(
            available=bool(seller_matches and item_matches and available),
            selected_item_id=selected_item,
        )

    def _get(self, url: str) -> str:
        request = Request(
            url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 Chrome/124 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "es-AR,es;q=0.9",
            },
        )
        for attempt in range(4):
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    return response.read().decode("utf-8", "ignore")
            except HTTPError as error:
                if error.code not in (429, 500, 502, 503, 504) or attempt == 3:
                    raise
            except (URLError, TimeoutError):
                if attempt == 3:
                    raise
            time.sleep(0.5 * (2**attempt))
        raise RuntimeError("No se pudo consultar el producto")

    @classmethod
    def _event_data(cls, source: str) -> dict:
        match = cls.EVENT_PATTERN.search(source)
        if not match:
            return {}
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            return {}

    @staticmethod
    def _normalize_text(source: str) -> str:
        replacements = str.maketrans("áéíóúüñ", "aeiouun")
        return re.sub(r"\s+", " ", source.lower().translate(replacements))


class AvailabilityStateStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> bool | None:
        if not self.path.exists():
            return None
        return bool(json.loads(self.path.read_text(encoding="utf-8"))["available"])

    def save(self, available: bool) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps({"available": available}, indent=2), encoding="utf-8"
        )
        os.replace(temporary, self.path)


class TargetMonitorService:
    def __init__(
        self,
        url: str,
        seller_id: str,
        item_ids: tuple[str, ...],
        title: str,
        client: TargetAvailabilityClient,
        store: AvailabilityStateStore,
        notifier: TelegramNotifier,
    ):
        self.url = url
        self.seller_id = seller_id
        self.item_ids = item_ids
        self.title = title
        self.client = client
        self.store = store
        self.notifier = notifier
        self.logger = logging.getLogger(__name__)

    def check_once(self) -> bool:
        result = self.client.check(self.url, self.seller_id, self.item_ids)
        previous = self.store.load()
        self.logger.info(
            "Producto objetivo: %s (item seleccionado: %s)",
            "DISPONIBLE" if result.available else "no disponible",
            result.selected_item_id or "no identificado",
        )

        should_alert = result.available and previous is not True
        if should_alert:
            publication = Publication(
                id=result.selected_item_id or "TARGET",
                seller_id=self.seller_id,
                title=self.title,
                price=Decimal("0"),
                currency_id="ARS",
                permalink=self.url,
            )
            self.notifier.send_publication(publication)
            self.logger.info("Alerta de disponibilidad enviada")

        self.store.save(result.available)
        return should_alert
