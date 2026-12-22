#Coordinate dense retrieval, BM25 retrieval and ranking fusion

from knowledgehub.retrieval.dense import dense_search
from knowledgehub.retrieval.lexical import bm25_search
from knowledgehub.retrieval.fusion import reciprocal_rank_fusion

def hybrid_search( #Used by rag/chain.py
    query: str,
    source_types=None,
    top_k=5,
    role="claims_officer",
    effective_date=None
):

    dense = dense_search(
    query,
    top_k=8, #Retrieve upto 8 semantically relevant chunks
    source_types=source_types,
    role=role,
    effective_date=effective_date
)

    bm25 = bm25_search(
    query,
    top_k=8,
    source_types=source_types,
    role=role,
    effective_date=effective_date
)

    # Apply the same metadata filter to BM25 results.
    if source_types:
        bm25 = [
            doc for doc in bm25
            if doc["metadata"].get("source_type") in source_types
        ]

    fused = reciprocal_rank_fusion(
        dense,
        bm25,
        k=60,
        top_k=top_k
    )

    return {
        "dense": dense,
        "bm25": bm25,
        "fused": fused,
        "reranked": fused
    }