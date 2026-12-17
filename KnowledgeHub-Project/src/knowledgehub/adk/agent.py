from google.adk.agents import LlmAgent

from knowledgehub.tools.claims import get_claim_details
from knowledgehub.retrieval.dense import dense_search


def adk_claim_lookup(claim_id: str) -> dict:
    """
    Retrieve authoritative synthetic claim details.

    Args:
        claim_id: Synthetic claim ID, such as CLM-1004.
    """

    return get_claim_details(claim_id)


def adk_search_knowledge(query: str) -> dict:
    """
    Search KnowledgeHub policy and SOP documents.

    Args:
        query: Question about synthetic policy or SOP evidence.
    """

    results = dense_search(
        query,
        top_k=5,
        source_types=["policy", "sop"],
        role="claims_officer"
    )

    return {
        "ok": True,
        "passages": [
            {
                "chunk_id": doc["chunk_id"],
                "document_id": doc["metadata"].get("document_id"),
                "source_type": doc["metadata"].get("source_type"),
                "page": doc["metadata"].get("page"),
                "content": doc["content"]
            }
            for doc in results
        ]
    }


root_agent = LlmAgent(
    name="knowledgehub_adk_poc",
    model="gemini-3.5-flash-lite",
    description="Synthetic motor-claims context assistant.",
    instruction="""
You are KnowledgeHub's Google ADK proof-of-concept agent.

Rules:
1. Retrieve claim details before discussing a specific claim.
2. Use the knowledge-search tool for policy and SOP evidence.
3. Answer only using returned tool results.
4. Cite document IDs and chunk IDs.
5. Never invent claim facts.
6. Historical claims are not binding policy rules.
7. Never approve, reject or settle claims.
8. All assessments are preliminary and require human review.
9. If evidence is insufficient, say so.
""",
    tools=[
        adk_claim_lookup,
        adk_search_knowledge
    ]
)