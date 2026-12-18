import io
import textwrap
import wave
from pathlib import Path
import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from backend.app.config import settings
from backend.app.core.eligibility import load_scheme_yamls
from backend.app.db.models import AuditLog, ContentItem
from backend.app.providers.tts import get_tts_provider
from sqlalchemy.orm import Session


def _load_font(size: int, lang: str) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/Nirmala.ttc",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _render_slide_frame(
    title: str,
    heading: str,
    body: str,
    subtitle: str,
    footer: str,
    lang: str,
    slide_idx: int,
) -> np.ndarray:
    width, height = 480, 854
    bg_colors = [(22, 66, 40), (20, 83, 45), (27, 67, 50), (15, 76, 58)]
    img = Image.new("RGB", (width, height), color=bg_colors[slide_idx % len(bg_colors)])
    draw = ImageDraw.Draw(img)

    title_font = _load_font(26, lang)
    heading_font = _load_font(24, lang)
    body_font = _load_font(20, lang)
    sub_font = _load_font(18, lang)

    draw.rectangle([20, 28, width - 20, 120], fill=(245, 158, 11), outline=(255, 255, 255), width=2)
    draw.text((34, 46), textwrap.fill(title, width=28), fill=(17, 24, 39), font=title_font)

    draw.rectangle([24, 150, width - 24, 620], fill=(255, 255, 255))
    draw.text((40, 175), heading, fill=(22, 101, 52), font=heading_font)
    wrapped_body = textwrap.fill(body, width=32)
    draw.text((40, 230), wrapped_body, fill=(31, 41, 55), font=body_font)

    draw.rectangle([20, 650, width - 20, 775], fill=(17, 24, 39))
    draw.text((32, 668), textwrap.fill(subtitle, width=34), fill=(253, 224, 71), font=sub_font)

    draw.text((32, 800), footer, fill=(209, 250, 229), font=sub_font)
    return np.array(img)


def generate_scheme_video(db: Session, content_item_id: int) -> str:
    item = db.query(ContentItem).filter(ContentItem.id == content_item_id).first()
    if not item:
        raise ValueError("Content item not found")
    if item.status != "approved":
        raise ValueError("Content must be approved by an officer before generating video")

    schemes = {s["id"]: s for s in load_scheme_yamls(db)}
    scheme = schemes.get(item.scheme_id)
    if not scheme:
        raise ValueError("Scheme not found")

    lang = item.lang or "kn"
    title = scheme.get("name_kn" if lang == "kn" else "name_en", item.scheme_id)
    benefit = scheme.get("benefit_summary_kn" if lang == "kn" else "benefit_summary", "")
    docs = ", ".join(scheme.get("documents", [])[:3])
    steps = " | ".join(scheme.get("apply_steps_kn" if lang == "kn" else "apply_steps_en", [])[:2])
    deadlines = ", ".join(scheme.get("deadlines", [])[:1]) or "Official Portal"
    verify_footer = "Illustrative - confirm with official portal" if scheme.get("verify", True) else "Official KSDA"

    slides = [
        ("Scheme Overview" if lang == "en" else "ಯೋಜನೆಯ ವಿವರ", benefit, item.draft[:120]),
        ("Required Documents" if lang == "en" else "ಅಗತ್ಯ ದಾಖಲೆಗಳು", docs, f"Documents: {docs}"[:110]),
        ("How to Apply & Deadline" if lang == "en" else "ಅರ್ಜಿ ವಿಧಾನ", f"{steps}\n\nDeadline: {deadlines}", steps[:110]),
    ]

    wav_bytes = get_tts_provider().synthesize(item.draft, lang=lang)
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        sample_rate = wf.getframerate()
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)

    out_path = settings.media_dir / f"{item.scheme_id}_{lang}_{item.id}.mp4"
    fps = 12
    secs_per_slide = 2
    total_frames = len(slides) * fps * secs_per_slide

    container = av.open(str(out_path), mode="w")
    v_stream = container.add_stream("libx264", rate=fps)
    v_stream.width = 480
    v_stream.height = 854
    v_stream.pix_fmt = "yuv420p"

    a_stream = container.add_stream("aac", rate=sample_rate)
    a_stream.layout = "mono"

    for s_idx, (heading, body, sub) in enumerate(slides):
        frame_arr = _render_slide_frame(title, heading, body, sub, verify_footer, lang, s_idx)
        for _ in range(fps * secs_per_slide):
            vframe = av.VideoFrame.from_ndarray(frame_arr, format="rgb24")
            for packet in v_stream.encode(vframe):
                container.mux(packet)

    for packet in v_stream.encode():
        container.mux(packet)

    target_samples = int((total_frames / float(fps)) * sample_rate)
    if len(pcm) < target_samples:
        padded = np.zeros(target_samples, dtype=np.int16)
        padded[: len(pcm)] = pcm
        pcm = padded
    else:
        pcm = pcm[:target_samples]

    chunk_size = 1024
    pts = 0
    for start in range(0, len(pcm), chunk_size):
        chunk = pcm[start : start + chunk_size].reshape(1, -1)
        aframe = av.AudioFrame.from_ndarray(chunk, format="s16", layout="mono")
        aframe.sample_rate = sample_rate
        aframe.pts = pts
        pts += chunk.shape[1]
        for packet in a_stream.encode(aframe):
            container.mux(packet)

    for packet in a_stream.encode():
        container.mux(packet)

    container.close()

    item.media_path = f"/media/{out_path.name}"
    db.add(AuditLog(actor="video", action="video_generated", entity_type="content_item", entity_id=str(item.id)))
    db.commit()
    return item.media_path
