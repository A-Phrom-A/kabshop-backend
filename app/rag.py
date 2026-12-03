import os
from typing import List, Tuple
import numpy as np
import faiss
from sqlmodel import Session, select

from app.models import Product

MODEL_NAME = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")
_embedder = None
_index = None
_product_ids: List[str] = []


def get_embedder():
    global _embedder
    if _embedder is None:
        from sentence_transformers import SentenceTransformer

        _embedder = SentenceTransformer(MODEL_NAME)
    return _embedder


def build_product_text(p: Product) -> str:
    tags = ", ".join(p.tags or [])
    desc = p.description or ""
    return f"passage: {p.name}. {desc}. Tags: {tags}. Price: {p.price} THB."


def reindex_products(session: Session) -> int:
    global _index, _product_ids
    products = session.exec(select(Product)).all()
    if not products:
        _index = None
        _product_ids = []
        return 0

    texts = [build_product_text(p) for p in products]
    embedder = get_embedder()
    embeddings = embedder.encode(texts, normalize_embeddings=True)
    embeddings = np.asarray(embeddings, dtype="float32")

    dim = embeddings.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(embeddings)

    _index = index
    _product_ids = [p.id for p in products]
    return len(_product_ids)


def search_products_rag(query: str, session: Session, top_k: int = 5) -> List[Tuple[Product, float]]:
    global _index, _product_ids
    if _index is None or not _product_ids:
        count = reindex_products(session)
        if count == 0:
            return []

    embedder = get_embedder()
    q_vec = embedder.encode([f"query: {query}"], normalize_embeddings=True)
    q_vec = np.asarray(q_vec, dtype="float32")

    k = min(top_k, len(_product_ids))
    scores, indices = _index.search(q_vec, k)

    results: List[Tuple[Product, float]] = []
    for idx, score in zip(indices[0], scores[0]):
        if idx < 0 or idx >= len(_product_ids):
            continue
        pid = _product_ids[idx]
        product = session.exec(select(Product).where(Product.id == pid)).first()
        if product:
            results.append((product, float(score)))
    return results
