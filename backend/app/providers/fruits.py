import json
from abc import ABC, abstractmethod
from typing import Any, Optional
from backend.app.config import settings


class FRUITSProvider(ABC):
    @abstractmethod
    def lookup_by_phone(self, phone: str) -> Optional[dict[str, Any]]:
        raise NotImplementedError


class MockFRUITSProvider(FRUITSProvider):
    def __init__(self) -> None:
        self._path = settings.synthetic_dir / "fruits_records.json"

    def lookup_by_phone(self, phone: str) -> Optional[dict[str, Any]]:
        if not self._path.exists():
            return None
        digits = "".join(ch for ch in phone if ch.isdigit())[-10:]
        with self._path.open("r", encoding="utf-8") as handle:
            records = json.load(handle)
        return records.get(digits)


def get_fruits_provider() -> FRUITSProvider:
    return MockFRUITSProvider()
