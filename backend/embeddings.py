"""Local semantic retrieval: fastembed (BAAI/bge-small-en-v1.5, CPU) + numpy cosine.

Vectors are cached in data/cache/embeddings.npz keyed by sha1(model + text), so a
rebuild only embeds new or changed texts. The model itself is cached in data/cache too.
"""

import hashlib
from pathlib import Path

import numpy as np

MODEL = "BAAI/bge-small-en-v1.5"
CACHE = Path(__file__).resolve().parent.parent / "data" / "cache"
NPZ = CACHE / "embeddings.npz"
MAX_CHARS = 700  # the model reads 512 tokens; the name and type lead every text


def _clip(text: str) -> str:
    return " ".join(text.split())[:MAX_CHARS]


def base_text(base: dict) -> str:
    # Name + D&D creature type ("beast", "undead"): the size word and alignment are noise.
    # Adding ability text dragged retrieval toward generic monsters (probe set, tests/test_output.py).
    kind = base.get("meta", "").split(",")[0].split(" ", 1)[-1]
    return f"{base['name']}. {kind}"


def card_text(card: dict) -> str:
    # Identity, not rules: oracle text hurt the type probes (names + flavor win), and the
    # abilities are retrieved line by line (abilities.py).
    return _clip(f"{card.get('name', '')}. {card.get('type_line', '')}. {card.get('flavor_text') or ''}")


def embed(texts: list) -> np.ndarray:
    """L2-normalised float32 vectors, one row per text (cached; batch-embeds the misses)."""
    keys = [hashlib.sha1(f"{MODEL}\n{t}".encode()).hexdigest() for t in texts]
    store = {}
    if NPZ.exists():
        with np.load(NPZ) as z:
            store = dict(zip(z["keys"].tolist(), z["vecs"]))
    todo = sorted({k: t for k, t in zip(keys, texts) if k not in store}.items())
    if todo:
        from fastembed import TextEmbedding  # lazy: a fully cached run never loads the model

        model = TextEmbedding(MODEL, cache_dir=str(CACHE / "fastembed"))
        vecs = np.array(list(model.embed([t for _, t in todo], batch_size=256)), dtype=np.float32)
        vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
        store.update({k: v for (k, _), v in zip(todo, vecs)})
        CACHE.mkdir(parents=True, exist_ok=True)
        # ponytail: entries are never pruned; delete the npz if it grows stale.
        np.savez(NPZ, keys=np.array(list(store)), vecs=np.stack(list(store.values())))
    return np.stack([store[k] for k in keys]) if keys else np.zeros((0, 384), np.float32)
