#Check which claim documents are present or missing

from pydantic import BaseModel, Field

class EvidenceFinding(BaseModel):
    required_evidence: list[str] = Field(default_factory=list)
    present_evidence: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    next_process_step: str = ""
    citations: list[dict] = Field(default_factory=list)

def evidence_specialist(claim: dict, evidence: list[dict]) -> dict:

    finding = EvidenceFinding()
    finding.present_evidence = list(
        claim.get("evidence_present") or []
    )

    finding.missing_evidence = list(
        claim.get("evidence_missing") or []
    )

    for doc in evidence:

        metadata = doc.get("metadata", {})

        if metadata.get("source_type") != "sop":
            continue

        finding.citations.append({
            "chunk_id": doc.get("chunk_id"),
            "document_id": metadata.get("document_id"),
            "page": metadata.get("page"),
            "section": metadata.get("section")
        })

    if finding.missing_evidence:

        finding.next_process_step = (
            "Request missing evidence from the claimant "
            "and keep the case open."
        )

    else:

        finding.next_process_step = (
            "Forward the evidence pack for human review."
        )

    return finding.model_dump()