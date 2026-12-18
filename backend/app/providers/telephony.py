from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class CallResult:
    call_id: str
    status: str
    notes: str = ""


class TelephonyProvider(ABC):
    @abstractmethod
    def answer(self, call_id: str) -> CallResult:
        raise NotImplementedError

    @abstractmethod
    def play(self, call_id: str, audio_bytes: bytes, text: str = "") -> CallResult:
        raise NotImplementedError

    @abstractmethod
    def listen(self, call_id: str, dtmf_or_text: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def hangup(self, call_id: str) -> CallResult:
        raise NotImplementedError

    @abstractmethod
    def dial(self, number: str, call_id: str) -> CallResult:
        raise NotImplementedError


class MockTelephonyProvider(TelephonyProvider):
    def __init__(self) -> None:
        self.events: list[dict[str, str]] = []

    def answer(self, call_id: str) -> CallResult:
        self.events.append({"call_id": call_id, "event": "answer"})
        return CallResult(call_id=call_id, status="answered")

    def play(self, call_id: str, audio_bytes: bytes, text: str = "") -> CallResult:
        self.events.append({"call_id": call_id, "event": "play", "text": text, "bytes": str(len(audio_bytes))})
        return CallResult(call_id=call_id, status="played", notes=text)

    def listen(self, call_id: str, dtmf_or_text: str) -> str:
        self.events.append({"call_id": call_id, "event": "listen", "input": dtmf_or_text})
        return dtmf_or_text.strip()

    def hangup(self, call_id: str) -> CallResult:
        self.events.append({"call_id": call_id, "event": "hangup"})
        return CallResult(call_id=call_id, status="completed")

    def dial(self, number: str, call_id: str) -> CallResult:
        digits = "".join(ch for ch in number if ch.isdigit())
        masked = f"XXXXXX{digits[-4:]}" if len(digits) >= 4 else "XXXXXX"
        self.events.append({"call_id": call_id, "event": "dial", "to": masked})
        return CallResult(call_id=call_id, status="ringing", notes=masked)


_telephony_singleton = MockTelephonyProvider()


def get_telephony_provider() -> TelephonyProvider:
    return _telephony_singleton
