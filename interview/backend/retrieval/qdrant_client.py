"""Résumé passages in Qdrant. Every search is limited to one application."""
import uuid

import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, FieldCondition, Filter, FilterSelector, MatchAny, MatchValue, PayloadSchemaType, PointStruct,
    VectorParams,
)

from config import Config
from retrieval.embeddings import bm25_scores, build_bm25, embed_batch

_client: QdrantClient | None = None


def get_qdrant_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(host=Config.QDRANT_HOST, port=Config.QDRANT_PORT, timeout=20)
    return _client


def ensure_collection() -> None:
    client = get_qdrant_client()
    if not client.collection_exists(Config.QDRANT_COLLECTION):
        client.create_collection(
            Config.QDRANT_COLLECTION,
            vectors_config=VectorParams(size=Config.DENSE_VECTOR_SIZE, distance=Distance.COSINE),
        )
        client.create_payload_index(Config.QDRANT_COLLECTION, 'application_id', PayloadSchemaType.KEYWORD)


def _only(application_ids: list[str]) -> Filter:
    return Filter(must=[FieldCondition(key='application_id', match=MatchAny(any=application_ids))])


def delete_passages(application_ids: list[str]) -> None:
    if application_ids:
        get_qdrant_client().delete(Config.QDRANT_COLLECTION, FilterSelector(filter=_only(application_ids)), wait=True)


def index_passages(application_id: str, passages: list[str]) -> None:
    ensure_collection()
    delete_passages([application_id])
    points = [
        PointStruct(
            id=str(uuid.uuid5(uuid.NAMESPACE_URL, f'{application_id}/{i}')), vector=vector,
            payload={'application_id': application_id, 'position': i, 'text': text},
        )
        for i, (text, vector) in enumerate(zip(passages, embed_batch(passages)))
    ]
    get_qdrant_client().upsert(Config.QDRANT_COLLECTION, points, wait=True)


def _scaled(values: np.ndarray) -> np.ndarray:
    return (values - values.min()) / (values.max() - values.min() + 1e-9)


def search_passages(application_id: str, queries: list[str], top_k: int) -> list[list[dict]]:
    """Hybrid search: dense similarity from Qdrant and BM25 word matching, weighted equally."""
    only_this = Filter(must=[FieldCondition(key='application_id', match=MatchValue(value=application_id))])
    results = []
    for query, vector in zip(queries, embed_batch(queries)):
        hits = get_qdrant_client().query_points(
            Config.QDRANT_COLLECTION, query=vector, query_filter=only_this, limit=40, with_payload=True,
        ).points
        if not hits:
            results.append([])
            continue
        dense = np.array([h.score for h in hits])
        sparse = bm25_scores(build_bm25([h.payload['text'] for h in hits]), query)
        order = np.argsort(_scaled(dense) + _scaled(sparse))[::-1][:top_k]
        results.append([{'position': hits[i].payload['position'], 'text': hits[i].payload['text']} for i in order])
    return results
