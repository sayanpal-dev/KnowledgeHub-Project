#Collect relevant policy document references without using LLM

from pydantic import BaseModel, Field

class PolicyFinding(BaseModel):
    applicable_clauses: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    citations: list[dict] = Field(default_factory=list)
    uncertainty: list[str] = Field(default_factory=list)

def policy_specialist(claim: dict, evidence: list[dict]) -> dict:

    finding = PolicyFinding()

    for doc in evidence:

        metadata = doc.get("metadata", {})

        if metadata.get("source_type") != "policy":
            continue

        document_id = metadata.get("document_id")

        if not document_id:
            continue

        # Record candidate policy sources.
        if document_id not in finding.applicable_clauses:
            finding.applicable_clauses.append(document_id)

        finding.citations.append({
            "chunk_id": doc.get("chunk_id"),
            "document_id": document_id,
            "page": metadata.get("page"),
            "section": metadata.get("section")
        })

    finding.uncertainty.append(
        "Policy applicability requires confirmation "
        "against the complete policy wording."
    )

    return finding.model_dump()