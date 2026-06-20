from __future__ import annotations

import logging

from .mercadolibre import MercadoLibreClient
from .public_store import PublicStoreClient
from .storage import JsonStateStore
from .telegram import TelegramNotifier


class MonitorService:
    def __init__(
        self,
        seller_ids: tuple[str, ...],
        client: MercadoLibreClient,
        store: JsonStateStore,
        notifier: TelegramNotifier,
        official_store_ids: tuple[str, ...] = (),
        store_urls: tuple[str, ...] = (),
        public_store_client: PublicStoreClient | None = None,
    ):
        self.seller_ids = seller_ids
        self.client = client
        self.store = store
        self.notifier = notifier
        self.official_store_ids = official_store_ids
        self.store_urls = store_urls
        self.public_store_client = public_store_client or PublicStoreClient()
        self.logger = logging.getLogger(__name__)

    def check_once(self) -> int:
        first_run = not self.store.exists()
        seen = self.store.load()
        publications = []

        for seller_id in self.seller_ids:
            try:
                publications.extend(self.client.get_publications(seller_id))
            except Exception:
                self.logger.exception("No se pudo consultar al vendedor %s", seller_id)

        for official_store_id in self.official_store_ids:
            try:
                publications.extend(
                    self.client.get_official_store_publications(official_store_id)
                )
            except Exception:
                self.logger.exception(
                    "No se pudo consultar la tienda oficial %s", official_store_id
                )

        for store_url in self.store_urls:
            try:
                publications.extend(
                    self.public_store_client.get_publications(store_url)
                )
            except Exception:
                self.logger.exception("No se pudo consultar la tienda publica %s", store_url)

        if not publications:
            return 0

        current_ids = {publication.id for publication in publications}
        if first_run:
            self.store.save(seen | current_ids)
            self.logger.info("Linea base creada con %d publicaciones", len(current_ids))
            return 0

        sent = 0
        for publication in publications:
            if publication.id in seen:
                continue
            try:
                self.notifier.send_publication(publication)
            except Exception:
                self.logger.exception("No se pudo notificar %s; se reintentara", publication.id)
                continue
            seen.add(publication.id)
            self.store.save(seen)
            sent += 1
            self.logger.info("Publicacion %s notificada", publication.id)
        return sent
