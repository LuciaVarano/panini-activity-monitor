from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Publication:
    id: str
    seller_id: str
    title: str
    price: Decimal
    currency_id: str
    permalink: str

