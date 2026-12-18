import math
import re
from collections import Counter
from pathlib import Path
from typing import Any
from backend.app.config import settings
from backend.app.core.trainer import get_trainer
from backend.app.providers.llm import get_llm_provider

_FORBIDDEN_PATTERNS = [
    r"\bexact\s+rupee\b",
    r"\baadhaar\b",
    r"\bbank\s+pin\b",
]


def _load_doc_chunks() -> list[dict[str, str]]:
    chunks: list[dict[str, str]] = []
    for path in sorted(Path(settings.docs_dir).glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        doc_id = path.stem
        for line in raw.splitlines():
            if line.lower().startswith("document id:"):
                doc_id = line.split(":", 1)[1].strip()
                break
        sections = [sec.strip() for sec in raw.split("\n## ") if sec.strip()]
        for sec in sections:
            chunks.append({"doc_id": doc_id, "text": sec})
    return chunks


def _tokens(text: str) -> list[str]:
    return [w for w in re.sub(r"[^\w\u0c80-\u0cff\s]", " ", text.lower()).split() if len(w) > 1]


def retrieve_documents(query: str, top_k: int = 2) -> list[dict[str, Any]]:
    chunks = _load_doc_chunks()
    q_toks = _tokens(query)
    if not chunks or not q_toks:
        return []
    q_set = Counter(q_toks)
    scored: list[dict[str, Any]] = []
    for ch in chunks:
        c_toks = _tokens(ch["text"])
        if not c_toks:
            continue
        c_cnt = Counter(c_toks)
        overlap = sum(min(q_set[t], c_cnt[t]) for t in q_set)
        score = overlap / math.sqrt(len(q_toks) * len(c_toks))
        scored.append({"doc_id": ch["doc_id"], "text": ch["text"], "score": round(score, 4)})
    scored.sort(key=lambda x: -x["score"])
    return scored[:top_k]


def answer_question(query: str, lang: str = "kn") -> dict[str, Any]:
    lower = query.lower()
    if any(word in lower for word in ("rs.", "rupees", "exact money", "how much money", "exact amount", "ಎಷ್ಟು ಹಣ", "ಹಣ ಎಷ್ಟು")):
        refusal = (
            "ನಿಖರವಾದ ಮೊತ್ತವನ್ನು ನಾವು ಊಹಿಸುವುದಿಲ್ಲ. ದಯವಿಟ್ಟು ಅಧಿಕೃತ ಯೋಜನೆ ಜಾಲತಾಣದಲ್ಲಿ ದೃಢೀಕರಿಸಿ."
            if lang == "kn"
            else "I cannot provide or invent exact monetary amounts not verified in official rules. Please confirm exact amounts on the official scheme portal."
        )
        return {
            "answered": True,
            "handoff": False,
            "confidence": 0.9,
            "answer": refusal,
            "citations": ["official-policy"],
        }

    trainer = get_trainer()
    trained_pred = trainer.predict(query, lang=lang)
    docs = retrieve_documents(query, top_k=2)
    doc_score = docs[0]["score"] if docs else 0.0
    combined_conf = round(max(trained_pred["confidence"], doc_score), 4)

    if combined_conf < settings.retrieval_confidence_min:
        return {
            "answered": False,
            "handoff": True,
            "confidence": combined_conf,
            "answer": "",
            "citations": [],
        }

    citations = [trained_pred["doc_id"]] if trained_pred.get("doc_id") else []
    if docs and docs[0]["doc_id"] not in citations:
        citations.append(docs[0]["doc_id"])

    if settings.llm_provider.lower() == "hosted" and settings.llm_api_key and docs:
        system_prompt = (
            f"Answer in simple {lang} using only the provided scheme document context. "
            "Never invent monetary amounts, dates, or eligibility rules. "
            "Never ask for Aadhaar, bank account numbers, or OTPs. Cite the Document ID."
        )
        context_text = "\n\n".join(f"[{d['doc_id']}]\n{d['text']}" for d in docs)
        llm_reply = get_llm_provider().generate(system_prompt, f"Context:\n{context_text}\n\nQuestion: {query}")
        if llm_reply:
            return {
                "answered": True,
                "handoff": False,
                "confidence": combined_conf,
                "answer": f"{llm_reply} [{', '.join(citations)}]",
                "citations": citations,
            }

    if trained_pred["confidence"] >= settings.retrieval_confidence_min and trained_pred["answer"]:
        ans = trained_pred["answer"]
    elif docs:
        snippet = docs[0]["text"].splitlines()
        ans = " ".join(snippet[:4])
    else:
        return {"answered": False, "handoff": True, "confidence": combined_conf, "answer": "", "citations": []}

    return {
        "answered": True,
        "handoff": False,
        "confidence": combined_conf,
        "answer": f"{ans} [{', '.join(citations)}]",
        "citations": citations,
    }
