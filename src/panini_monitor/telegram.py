from __future__ import annotations

import json
from html import escape
from urllib.request import Request, urlopen

from .models import Publication


class TelegramNotifier:
    def __init__(self, token: str, chat_id: str, timeout: float = 10.0):
        self.url = f"https://api.telegram.org/bot{token}/sendMessage"
        self.chat_id = chat_id
        self.timeout = timeout

    def send_publication(self, publication: Publication) -> None:
        price = f"{publication.price:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        price_line = f"Precio: ${price}\n\n" if publication.price > 0 else ""
        text = (
            "<b>NUEVO PRODUCTO PANINI</b>\n\n"
            f"<b>{escape(publication.title)}</b>\n"
            f"{price_line}"
            '<a href="' + escape(publication.permalink, quote=True) + '">Comprar en Mercado Libre</a>'
        )
        request = Request(
            self.url,
            data=json.dumps({
                "chat_id": self.chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=self.timeout) as response:
            result = json.load(response)
        if not result.get("ok"):
            raise RuntimeError(f"Telegram rechazo el mensaje: {result}")

    def send_activity(
        self,
        heading: str,
        publication: Publication,
        detail: str = "",
    ) -> None:
        parts = [
            f"<b>{escape(heading)}</b>",
            f"<b>{escape(publication.title)}</b>",
        ]
        if detail:
            parts.append(escape(detail))
        parts.append(
            '<a href="'
            + escape(publication.permalink, quote=True)
            + '">Abrir en Mercado Libre</a>'
        )
        text = "\n\n".join(parts)
        request = Request(
            self.url,
            data=json.dumps(
                {
                    "chat_id": self.chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": False,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=self.timeout) as response:
            result = json.load(response)
        if not result.get("ok"):
            raise RuntimeError(f"Telegram rechazo el mensaje: {result}")
