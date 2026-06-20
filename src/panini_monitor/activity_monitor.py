from __future__ import annotations

import html
import json
import logging
import os
import re
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path

from .models import Publication
from .public_store import PublicStoreClient
from .target_monitor import TargetAvailabilityClient
from .telegram import TelegramNotifier


@dataclass
class ItemState:
    id: str
    title: str
    permalink: str
    price: str
    active: bool
    missing_checks: int = 0


class ActivityStateStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> tuple[bool, dict[str, ItemState]]:
        if not self.path.exists():
            return False, {}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        items = {
            item_id: ItemState(**value)
            for item_id, value in data.get("items", {}).items()
        }
        return bool(data.get("initialized")), items

    def save(self, items: dict[str, ItemState]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(
                {
                    "initialized": True,
                    "items": {key: asdict(value) for key, value in items.items()},
                },
                ensure_ascii=True,
                indent=2,
            ),
            encoding="utf-8",
        )
        os.replace(temporary, self.path)


class SellerActivityClient:
    TITLE_PATTERN = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)

    def __init__(self, timeout: float = 10.0):
        self.store_client = PublicStoreClient(timeout)
        self.item_client = TargetAvailabilityClient(timeout)
        self.rejected_ids: set[str] = set()

    def active_items(self, store_url: str, seller_id: str) -> dict[str, ItemState]:
        candidates = self.store_client.get_publications(store_url)
        active = {}
        for candidate in candidates:
            if candidate.id in self.rejected_ids:
                continue
            inspected = self._inspect(candidate, seller_id)
            if inspected is None:
                self.rejected_ids.add(candidate.id)
                continue
            if inspected.active:
                active[inspected.id] = inspected
        logging.getLogger(__name__).info(
            "Pagina analizada: %d candidatos, %d publicaciones activas de PANINI",
            len(candidates),
            len(active),
        )
        return active

    def _inspect(self, candidate: Publication, seller_id: str) -> ItemState | None:
        source = self.item_client._get(candidate.permalink)
        decoded = html.unescape(source.replace("\\/", "/"))
        event = self.item_client._event_data(decoded)
        selected_seller = str(event.get("seller_id", ""))
        selected_item = str(event.get("item_id", candidate.id)).upper().replace("-", "")
        if selected_seller != seller_id or selected_item != candidate.id:
            return None

        quantity = event.get("available_quantity")
        normalized_text = self.item_client._normalize_text(decoded)
        if isinstance(quantity, (int, float)):
            available = quantity > 0
        else:
            available = (
                any(marker in normalized_text for marker in self.item_client.BUY_MARKERS)
                and not any(
                    marker in normalized_text
                    for marker in self.item_client.UNAVAILABLE_MARKERS
                )
            )

        title_match = self.TITLE_PATTERN.search(decoded)
        title = candidate.title
        if title_match:
            title = re.sub(r"\s+", " ", html.unescape(title_match.group(1))).strip()
            title = re.sub(r"\s*[|\-]\s*Mercado\s*Libre.*$", "", title, flags=re.I)

        price_value = event.get("price", 0)
        try:
            price = str(Decimal(str(price_value)))
        except Exception:
            price = "0"

        return ItemState(
            id=selected_item,
            title=title,
            permalink=candidate.permalink,
            price=price,
            active=available,
        )


class SellerActivityService:
    def __init__(
        self,
        store_url: str,
        seller_id: str,
        missing_confirmations: int,
        client: SellerActivityClient,
        store: ActivityStateStore,
        notifier: TelegramNotifier,
    ):
        self.store_url = store_url
        self.seller_id = seller_id
        self.missing_confirmations = missing_confirmations
        self.client = client
        self.store = store
        self.notifier = notifier
        self.logger = logging.getLogger(__name__)

    def check_once(self) -> int:
        initialized, states = self.store.load()
        current = self.client.active_items(self.store_url, self.seller_id)
        events = 0

        if not initialized:
            self.store.save(current)
            self.logger.info(
                "Linea base del vendedor creada con %d publicaciones activas",
                len(current),
            )
            return 0

        for item_id, item in current.items():
            previous = states.get(item_id)
            if previous is None:
                self._notify("NUEVA PUBLICACION PANINI", item)
                events += 1
            elif not previous.active:
                self._notify("PUBLICACION REACTIVADA", item)
                events += 1
            elif self._price_changed(previous.price, item.price):
                self._notify(
                    "PRECIO MODIFICADO",
                    item,
                    f"Antes: ${previous.price} | Ahora: ${item.price}",
                )
                events += 1
            item.active = True
            item.missing_checks = 0
            states[item_id] = item

        for item_id, previous in list(states.items()):
            if item_id in current or not previous.active:
                continue
            previous.missing_checks += 1
            if previous.missing_checks >= self.missing_confirmations:
                previous.active = False
                self._notify("PUBLICACION PAUSADA O RETIRADA", previous)
                events += 1

        self.store.save(states)
        self.logger.info(
            "Revision completa: %d activas, %d evento(s)", len(current), events
        )
        return events

    def _notify(self, heading: str, state: ItemState, detail: str = "") -> None:
        self.notifier.send_activity(
            heading,
            Publication(
                id=state.id,
                seller_id=self.seller_id,
                title=state.title,
                price=Decimal(state.price),
                currency_id="ARS",
                permalink=state.permalink,
            ),
            detail,
        )

    @staticmethod
    def _price_changed(previous: str, current: str) -> bool:
        return Decimal(previous) > 0 and Decimal(current) > 0 and previous != current
