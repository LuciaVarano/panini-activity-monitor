from __future__ import annotations

import json
import time
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .models import Publication


class MercadoLibreClient:
    BASE_URL = "https://api.mercadolibre.com"

    def __init__(self, timeout: float = 10.0, access_token: str | None = None):
        self.timeout = timeout
        self.access_token = access_token

    def get_publications(self, seller_id: str) -> list[Publication]:
        return self._search({"seller_id": seller_id}, seller_id)

    def get_official_store_publications(self, official_store_id: str) -> list[Publication]:
        return self._search({"official_store_id": official_store_id}, f"store:{official_store_id}")

    def _search(self, filters: dict[str, str], source_id: str) -> list[Publication]:
        url = f"{self.BASE_URL}/sites/MLA/search?{urlencode({**filters, 'limit': 50})}"
        headers = {"User-Agent": "PaniniMonitor/1.0", "Accept": "application/json"}
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        request = Request(url, headers=headers)
        data = self._get_json_with_retries(request)
        results = data.get("results", [])
        return [self._parse(item, source_id) for item in results]

    def _get_json_with_retries(self, request: Request) -> dict:
        for attempt in range(4):
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    return json.load(response)
            except HTTPError as error:
                if error.code == 403:
                    raise PermissionError(
                        "Mercado Libre rechazo la consulta (HTTP 403). "
                        "Configure un MELI_ACCESS_TOKEN oficial y verifique sus permisos."
                    ) from error
                if error.code not in (429, 500, 502, 503, 504) or attempt == 3:
                    raise
            except (URLError, TimeoutError):
                if attempt == 3:
                    raise
            time.sleep(0.5 * (2**attempt))
        raise RuntimeError("No se pudo consultar Mercado Libre")

    @staticmethod
    def _parse(item: dict, seller_id: str) -> Publication:
        return Publication(
            id=str(item["id"]),
            seller_id=seller_id,
            title=str(item["title"]),
            price=Decimal(str(item["price"])),
            currency_id=str(item.get("currency_id", "ARS")),
            permalink=str(item["permalink"]),
        )
