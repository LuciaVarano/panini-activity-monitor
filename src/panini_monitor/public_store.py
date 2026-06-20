from __future__ import annotations

import html
import re
import time
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .models import Publication


class PublicStoreClient:
    ITEM_PATTERN = re.compile(r"MLA-?\d{8,}", re.IGNORECASE)
    URL_PATTERN = re.compile(r'https?://[^"\'<>\\\s]+')

    def __init__(self, timeout: float = 10.0):
        self.timeout = timeout

    def get_publications(self, store_url: str) -> list[Publication]:
        request = Request(
            store_url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 Chrome/124 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "es-AR,es;q=0.9",
            },
        )
        source = self._get_text_with_retries(request)
        return self._parse(source, store_url)

    def _get_text_with_retries(self, request: Request) -> str:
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
        raise RuntimeError("No se pudo consultar la tienda publica")

    @classmethod
    def _parse(cls, source: str, store_url: str) -> list[Publication]:
        decoded = html.unescape(source.replace("\\/", "/"))
        item_ids = {
            match.group(0).upper().replace("-", "")
            for match in cls.ITEM_PATTERN.finditer(decoded)
        }
        urls = cls.URL_PATTERN.findall(decoded)
        publications = []
        for item_id in sorted(item_ids):
            permalink = cls._find_permalink(urls, item_id)
            if not permalink:
                permalink = f"https://articulo.mercadolibre.com.ar/{item_id}"
            publications.append(
                Publication(
                    id=item_id,
                    seller_id=store_url,
                    title=f"Nueva publicacion PANINI ({item_id})",
                    price=Decimal("0"),
                    currency_id="ARS",
                    permalink=permalink,
                )
            )
        return publications

    @classmethod
    def _find_permalink(cls, urls: list[str], item_id: str) -> str | None:
        for url in urls:
            normalized = url.upper().replace("-", "")
            if (
                item_id in normalized
                and "mercadolibre.com.ar" in url.lower()
                and "api.mercadolibre" not in url.lower()
            ):
                return url.rstrip(".,;)")
        return None
