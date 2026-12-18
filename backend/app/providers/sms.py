from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class SMSReceipt:
    phone_masked: str
    message: str
    delivered: bool = True


class SMSProvider(ABC):
    @abstractmethod
    def send_sms(self, phone: str, message: str) -> SMSReceipt:
        raise NotImplementedError


class MockSMSProvider(SMSProvider):
    def __init__(self) -> None:
        self.sent_log: list[SMSReceipt] = []

    def send_sms(self, phone: str, message: str) -> SMSReceipt:
        digits = "".join(ch for ch in phone if ch.isdigit())
        masked = f"XXXXXX{digits[-4:]}" if len(digits) >= 4 else "XXXXXX"
        receipt = SMSReceipt(phone_masked=masked, message=message, delivered=True)
        self.sent_log.append(receipt)
        return receipt


_sms_singleton = MockSMSProvider()


def get_sms_provider() -> SMSProvider:
    return _sms_singleton
