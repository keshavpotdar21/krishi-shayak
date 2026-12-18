from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
from backend.app.config import settings


@dataclass
class Transcript:
    text: str
    language: str
    confidence: float


class STTProvider(ABC):
    @abstractmethod
    def transcribe(self, audio: bytes, lang_hint: Optional[str] = None, filename: str = "") -> Transcript:
        raise NotImplementedError


class MockSpeechProvider(STTProvider):
    SAMPLE_CLIPS = {
        "kn_pmkisan": ("ಪಿಎಂ ಕಿಸಾನ್ ಯೋಜನೆಗೆ ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?", "kn"),
        "kn_schemes": ("ನನ್ನ ಯೋಜನೆಗಳು ತೋರಿಸಿ", "kn"),
        "kn_bhagya": ("ಕೃಷಿ ಭಾಗ್ಯ ಹೊಂಡ ಯೋಜನೆ ಮಾಹಿತಿ ನೀಡಿ", "kn"),
        "en_pmkisan": ("What documents are needed for PM-KISAN?", "en"),
        "en_schemes": ("Show my eligible schemes", "en"),
        "en_pmfby": ("How do I apply for crop insurance PMFBY?", "en"),
    }

    def transcribe(self, audio: bytes, lang_hint: Optional[str] = None, filename: str = "") -> Transcript:
        lower_name = (filename or "").lower()
        for key, (phrase, lang) in self.SAMPLE_CLIPS.items():
            if key in lower_name:
                return Transcript(text=phrase, language=lang, confidence=0.96)
        try:
            decoded = audio.decode("utf-8", errors="ignore").strip()
            if decoded.startswith("TEXT:"):
                raw_text = decoded[5:].strip()
                detected = "kn" if any("\u0c80" <= ch <= "\u0cff" for ch in raw_text) else (lang_hint or "en")
                return Transcript(text=raw_text, language=detected, confidence=0.94)
        except Exception:
            pass
        if lang_hint == "en":
            return Transcript(text="What documents are needed for PM-KISAN?", language="en", confidence=0.88)
        return Transcript(text="ಪಿಎಂ ಕಿಸಾನ್ ಯೋಜನೆಗೆ ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?", language="kn", confidence=0.90)


class BhashiniSTTProvider(MockSpeechProvider):
    pass


class SarvamSTTProvider(MockSpeechProvider):
    pass


class GoogleSTTProvider(MockSpeechProvider):
    pass


def get_stt_provider() -> STTProvider:
    mode = settings.stt_provider.lower()
    if mode == "bhashini":
        return BhashiniSTTProvider()
    if mode == "sarvam":
        return SarvamSTTProvider()
    if mode == "google":
        return GoogleSTTProvider()
    return MockSpeechProvider()
