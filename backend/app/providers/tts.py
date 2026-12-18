import asyncio
import io
import math
import struct
import threading
import wave
from abc import ABC, abstractmethod
import av
import edge_tts
import numpy as np
from gtts import gTTS
from backend.app.config import settings


class TTSProvider(ABC):
    @abstractmethod
    def synthesize(self, text: str, lang: str = "kn") -> bytes:
        raise NotImplementedError


def build_melodic_wav(text: str, lang: str = "kn") -> bytes:
    sample_rate = 16000
    duration_sec = min(3.2, max(0.8, len(text) * 0.04))
    total_samples = int(sample_rate * duration_sec)
    base_freq = 290.0 if lang == "kn" else 260.0
    frames = bytearray()
    syllables = max(3, min(14, len(text.split()) + 2))
    seg_len = max(1, total_samples // syllables)
    for idx in range(total_samples):
        seg = idx // seg_len
        freq = base_freq + (seg % 4) * 35.0
        pos_in_seg = (idx % seg_len) / float(seg_len)
        envelope = math.sin(math.pi * pos_in_seg)
        sample_val = int(9500.0 * envelope * math.sin(2.0 * math.pi * freq * (idx / float(sample_rate))))
        frames.extend(struct.pack("<h", max(-32767, min(32767, sample_val))))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(bytes(frames))
    return buf.getvalue()


def _mp3_bytes_to_wav(mp3_bytes: bytes) -> bytes:
    inp = av.open(io.BytesIO(mp3_bytes), format="mp3")
    resampler = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks = []
    for frame in inp.decode(audio=0):
        for resampled in resampler.resample(frame):
            chunks.append(resampled.to_ndarray().reshape(-1))
    inp.close()
    if not chunks:
        raise ValueError("Empty decoded audio")
    pcm = np.concatenate(chunks).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


async def _edge_tts_mp3(text: str, voice: str) -> bytes:
    comm = edge_tts.Communicate(text, voice)
    out = bytearray()
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            out.extend(chunk["data"])
    return bytes(out)


def _run_async_coro(coro):
    result_box = {}
    error_box = {}

    def runner():
        try:
            result_box["value"] = asyncio.run(coro)
        except Exception as exc:
            error_box["error"] = exc

    try:
        asyncio.get_running_loop()
        t = threading.Thread(target=runner, daemon=True)
        t.start()
        t.join(timeout=10)
        if "error" in error_box:
            raise error_box["error"]
        return result_box.get("value", b"")
    except RuntimeError:
        return asyncio.run(coro)


_TTS_CACHE: dict[tuple[str, str], bytes] = {}


class NeuralBilingualTTSProvider(TTSProvider):
    def synthesize(self, text: str, lang: str = "kn") -> bytes:
        clean_text = (text or "").strip()
        if not clean_text:
            return build_melodic_wav("ok", lang=lang)
        norm_lang = "kn" if lang == "kn" or any("\u0c80" <= ch <= "\u0cff" for ch in clean_text) else "en"
        cache_key = (norm_lang, clean_text)
        if cache_key in _TTS_CACHE:
            return _TTS_CACHE[cache_key]

        voice = "kn-IN-SapnaNeural" if norm_lang == "kn" else "en-IN-NeerjaNeural"
        try:
            mp3_data = _run_async_coro(_edge_tts_mp3(clean_text[:500], voice))
            if mp3_data:
                wav_data = _mp3_bytes_to_wav(mp3_data)
                if len(_TTS_CACHE) > 200:
                    _TTS_CACHE.clear()
                _TTS_CACHE[cache_key] = wav_data
                return wav_data
        except Exception:
            pass

        try:
            mp3_buf = io.BytesIO()
            gTTS(text=clean_text[:500], lang="kn" if norm_lang == "kn" else "en").write_to_fp(mp3_buf)
            wav_data = _mp3_bytes_to_wav(mp3_buf.getvalue())
            _TTS_CACHE[cache_key] = wav_data
            return wav_data
        except Exception:
            pass

        return build_melodic_wav(clean_text, lang=norm_lang)


class MockSpeechTTSProvider(NeuralBilingualTTSProvider):
    pass


class BhashiniTTSProvider(NeuralBilingualTTSProvider):
    pass


class SarvamTTSProvider(NeuralBilingualTTSProvider):
    pass


class GoogleTTSProvider(NeuralBilingualTTSProvider):
    pass


def get_tts_provider() -> TTSProvider:
    mode = settings.tts_provider.lower()
    if mode == "bhashini":
        return BhashiniTTSProvider()
    if mode == "sarvam":
        return SarvamTTSProvider()
    if mode == "google":
        return GoogleTTSProvider()
    return MockSpeechTTSProvider()
