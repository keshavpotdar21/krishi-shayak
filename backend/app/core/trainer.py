import json
import math
import re
from collections import Counter
from typing import Any
from backend.app.config import settings

_KN_SUFFIXES = (
    "ಯಲ್ಲಿ", "ಗಳಲ್ಲಿ", "ಗಳಿಗೆ", "ಗಳನ್ನು", "ಗಳಿಂದ", "ವನ್ನು", "ದಲ್ಲಿ", "ನಲ್ಲಿ",
    "ಗಾಗಿ", "ದಿಂದ", "ಗಳು", "ನ್ನು", "ಕ್ಕೆ", "ಗೆ", "ದ", "ನ", "ಯ",
)

_SYNONYMS = {
    "pm": "ಪಿಎಂ",
    "kisan": "ಕಿಸಾನ್",
    "pmkisan": "ಪಿಎಂ ಕಿಸಾನ್",
    "pmfby": "ಫಸಲ್ ಬಿಮಾ",
    "insurance": "ವಿಮೆ",
    "crop": "ಬೆಳೆ",
    "kcc": "ಕೆಸಿಸಿ",
    "loan": "ಸಾಲ",
    "credit": "ಕ್ರೆಡಿಟ್",
    "bhagya": "ಭಾಗ್ಯ",
    "pond": "ಹೊಂಡ",
    "pmfme": "ಪಿಎಂಎಫ್ಎಂಇ",
    "food": "ಆಹಾರ",
    "processing": "ಸಂಸ್ಕರಣೆ",
    "documents": "ದಾಖಲೆ",
    "document": "ದಾಖಲೆ",
    "docs": "ದಾಖಲೆ",
    "bank": "ಬ್ಯಾಂಕ್",
    "fruits": "ಫ್ರೂಟ್ಸ್",
    "aadhaar": "ಆಧಾರ್",
    "otp": "ಒಟಿಪಿ",
    "rtc": "ಆರ್ಟಿಸಿ",
    "pahani": "ಪಹಣಿ",
    "scheme": "ಯೋಜನೆ",
    "schemes": "ಯೋಜನೆ",
    "apply": "ಅರ್ಜಿ",
}


def _stem_word(word: str) -> str:
    if any("\u0c80" <= ch <= "\u0cff" for ch in word):
        for suf in _KN_SUFFIXES:
            if len(word) > len(suf) + 2 and word.endswith(suf):
                return word[: -len(suf)]
    return word


def _tokenize_bilingual(text: str) -> list[str]:
    cleaned = re.sub(r"[^\w\u0c80-\u0cff\s]", " ", text.lower())
    raw_words = [w for w in cleaned.split() if len(w) > 1]
    tokens: list[str] = []
    for w in raw_words:
        stemmed = _stem_word(w)
        tokens.append(w)
        if stemmed != w:
            tokens.append(stemmed)
        syn = _SYNONYMS.get(w) or _SYNONYMS.get(stemmed)
        if syn:
            for s_tok in syn.split():
                tokens.append(s_tok)
        if len(stemmed) >= 3:
            for i in range(len(stemmed) - 2):
                tokens.append(stemmed[i : i + 3])
        if len(stemmed) >= 4:
            for i in range(len(stemmed) - 3):
                tokens.append(stemmed[i : i + 4])
    return tokens


def _word_roots(text: str) -> set[str]:
    cleaned = re.sub(r"[^\w\u0c80-\u0cff\s]", " ", text.lower())
    roots: set[str] = set()
    for w in cleaned.split():
        if len(w) <= 1:
            continue
        st = _stem_word(w)
        roots.add(st)
        syn = _SYNONYMS.get(w) or _SYNONYMS.get(st)
        if syn:
            roots.update(syn.split())
    return roots


class BilingualQATrainer:
    def __init__(self) -> None:
        self.dataset_path = settings.training_dir / "qa_pairs.jsonl"
        self.weights_path = settings.training_dir / "model_weights.json"
        self.records: list[dict[str, Any]] = []
        self.idf: dict[str, float] = {}
        self.vectors: list[dict[str, float]] = []
        self.intent_priors: dict[str, float] = {}
        self.trained_accuracy: float = 0.0
        self.load_or_train()

    def load_dataset(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        if not self.dataset_path.exists():
            return rows
        with self.dataset_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return rows

    def train(self) -> dict[str, Any]:
        self.records = self.load_dataset()
        if not self.records:
            return {"samples": 0, "accuracy": 0.0, "vocab_size": 0}

        doc_freq: Counter[str] = Counter()
        tokenized_docs: list[list[str]] = []
        intent_counts: Counter[str] = Counter()

        for row in self.records:
            tokens = _tokenize_bilingual(row["question"])
            tokenized_docs.append(tokens)
            for tok in set(tokens):
                doc_freq[tok] += 1
            intent_counts[row["intent"]] += 1

        total_docs = len(self.records)
        self.idf = {
            tok: math.log((1.0 + total_docs) / (1.0 + df)) + 1.0
            for tok, df in doc_freq.items()
        }
        self.vectors = []
        for tokens in tokenized_docs:
            tf = Counter(tokens)
            vec = {tok: (cnt / max(1, len(tokens))) * self.idf[tok] for tok, cnt in tf.items()}
            norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            self.vectors.append({tok: v / norm for tok, v in vec.items()})

        self.intent_priors = {k: v / float(total_docs) for k, v in intent_counts.items()}

        correct = 0
        for row in self.records:
            pred = self.predict(row["question"], lang=row.get("lang"))
            if pred["intent"] == row["intent"]:
                correct += 1
        self.trained_accuracy = round(correct / float(total_docs), 4)

        self.weights_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "records": self.records,
            "idf": self.idf,
            "vectors": self.vectors,
            "intent_priors": self.intent_priors,
            "trained_accuracy": self.trained_accuracy,
        }
        self.weights_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return {
            "samples": total_docs,
            "accuracy": self.trained_accuracy,
            "vocab_size": len(self.idf),
            "intents": len(self.intent_priors),
        }

    def load_or_train(self) -> None:
        if self.weights_path.exists():
            try:
                payload = json.loads(self.weights_path.read_text(encoding="utf-8"))
                self.records = payload["records"]
                self.idf = payload["idf"]
                self.vectors = payload["vectors"]
                self.intent_priors = payload.get("intent_priors", {})
                self.trained_accuracy = float(payload.get("trained_accuracy", 0.0))
                if len(self.records) >= len(self.load_dataset()):
                    return
            except Exception:
                pass
        self.train()

    def add_sample_and_retrain(
        self,
        question: str,
        answer: str,
        lang: str,
        intent: str,
        doc_id: str = "doc-custom",
    ) -> dict[str, Any]:
        self.dataset_path.parent.mkdir(parents=True, exist_ok=True)
        rows = self.load_dataset()
        new_id = f"t{len(rows) + 1}"
        entry = {
            "id": new_id,
            "lang": lang,
            "intent": intent,
            "question": question.strip(),
            "answer": answer.strip(),
            "doc_id": doc_id,
        }
        with self.dataset_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return self.train()

    def predict(self, query: str, lang: str | None = None) -> dict[str, Any]:
        if not self.records or not self.idf:
            return {"matched": False, "confidence": 0.0, "intent": "unknown", "answer": "", "doc_id": ""}

        tokens = _tokenize_bilingual(query)
        q_roots = _word_roots(query)
        tf = Counter(tokens)
        q_vec: dict[str, float] = {}
        for tok, cnt in tf.items():
            if tok in self.idf:
                q_vec[tok] = (cnt / max(1, len(tokens))) * self.idf[tok]
        norm = math.sqrt(sum(v * v for v in q_vec.values()))
        if norm == 0.0:
            return {"matched": False, "confidence": 0.0, "intent": "unknown", "answer": "", "doc_id": ""}
        q_vec = {tok: v / norm for tok, v in q_vec.items()}

        best_score = -1.0
        best_record = self.records[0]
        for rec, vec in zip(self.records, self.vectors):
            cos_sim = sum(q_vec[t] * vec[t] for t in q_vec if t in vec)
            r_roots = _word_roots(rec["question"])
            union_len = len(q_roots | r_roots) or 1
            jaccard = len(q_roots & r_roots) / float(union_len)
            score = 0.78 * cos_sim + 0.22 * jaccard
            if lang and rec.get("lang") == lang:
                score *= 1.15
            if score > best_score:
                best_score = score
                best_record = rec

        bounded_conf = round(min(0.99, max(0.0, best_score)), 4)
        return {
            "matched": bounded_conf >= settings.retrieval_confidence_min,
            "confidence": bounded_conf,
            "intent": best_record["intent"],
            "answer": best_record["answer"],
            "doc_id": best_record["doc_id"],
            "lang": best_record.get("lang", "en"),
        }


_trainer_singleton: BilingualQATrainer | None = None


def get_trainer() -> BilingualQATrainer:
    global _trainer_singleton
    if _trainer_singleton is None:
        _trainer_singleton = BilingualQATrainer()
    return _trainer_singleton
