"""Small allowlisted corpus and offline MiniLM search. No remote inference."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re

import numpy as np

MODEL = Path(__file__).resolve().parents[1] / "datasets" / "graphrag-model"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
HASHES = {
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    "model_quint8_avx2.onnx": "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
}
TOPICS = frozenset({"overlap", "merchant", "card", "timing", "coverage",
                    "identity", "explanation", "outcomes"})
STOP = set("the and from this with for that how many does what can was are did why have were".split())


def terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", text.lower())) - STOP


class MiniLM:
    def __init__(self, folder: Path = MODEL):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for name, digest in HASHES.items():
            if sha256((folder / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"unexpected model checksum for {name}")
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(folder / "model_quint8_avx2.onnx"), sess_options=options,
            providers=["CPUExecutionProvider"],
        )

    def __call__(self, texts: list[str]) -> np.ndarray:
        batch = self.tokenizer.encode_batch(texts)
        ids = np.array([item.ids for item in batch], dtype=np.int64)
        if ids.shape[1] > 256:
            raise ValueError("shorten the question to fit the embedding model")
        mask = np.array([item.attention_mask for item in batch], dtype=np.int64)
        inputs = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        hidden = self.session.run(None, {i.name: inputs[i.name] for i in self.session.get_inputs()})[0]
        pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
        return pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)


@dataclass(frozen=True)
class Passage:
    topic: str
    text: str
    revision: str

    @property
    def source(self) -> str:
        return f"graphrag/guidance.md#{self.topic}"


def corpus(allowed: frozenset[str]) -> list[Passage]:
    document = Path(__file__).with_name("guidance.md").read_text(encoding="utf-8")
    digest = sha256(document.encode()).hexdigest()
    result = []
    for section in document.split("\n## ")[1:]:
        title, text = section.split("\n", 1)
        topic = title.lower()
        if topic in TOPICS and topic in allowed:
            result.append(Passage(topic, text.strip(), digest))
    return result


def search(question: str, allowed: frozenset[str], context_topics: set[str],
           *, embed=None, limit: int = 2) -> list[dict]:
    if not 1 <= limit <= 3 or not question.strip() or len(question) > 500:
        raise ValueError("expected a question of 1–500 characters and 1–3 passages")
    passages = {(p.source, p.revision): p for p in corpus(allowed)}
    if not passages:
        return []
    vectors = (embed or MiniLM())([question] + [p.text for p in passages.values()])
    query = terms(question)
    hits = []
    for p, cosine in zip(passages.values(), vectors[1:] @ vectors[0], strict=True):
        lexical = len(query & terms(p.text)) / max(1, len(query))
        # Graph context can reorder matches, but cannot qualify an unrelated passage.
        relevance = 0.8 * float(cosine) + 0.2 * lexical
        if relevance < 0.26:
            continue
        score = relevance + (0.04 if p.topic in context_topics else 0.0)
        hits.append(dict(source=p.source, revision=p.revision, passage=p.text,
                         published="2027-01-02", score=round(score, 6)))
    return sorted(hits, key=lambda h: (-h["score"], h["source"]))[:limit]
