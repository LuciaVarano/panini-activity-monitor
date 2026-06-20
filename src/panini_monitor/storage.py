from __future__ import annotations

import json
import os
from pathlib import Path


class JsonStateStore:
    def __init__(self, path: Path):
        self.path = path

    def exists(self) -> bool:
        return self.path.exists()

    def load(self) -> set[str]:
        if not self.path.exists():
            return set()
        with self.path.open(encoding="utf-8") as file:
            data = json.load(file)
        return set(data.get("seen_item_ids", []))

    def save(self, item_ids: set[str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        with temporary.open("w", encoding="utf-8") as file:
            json.dump(
                {"seen_item_ids": sorted(item_ids)},
                file,
                ensure_ascii=True,
                indent=2,
            )
            file.flush()
            os.fsync(file.fileno())
        temporary.replace(self.path)

