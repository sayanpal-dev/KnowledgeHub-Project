from pydantic import BaseModel, Field


# --------------------------------------------------
# 1. Structured assessment output
# --------------------------------------------------

class MultiAgentAssessment(BaseModel):

    claim_id: str

    claim_status: str

    policy_finding: dict

    evidence_finding: dict

    repair_finding: dict

    policy_result: dict

    citations: list[dict] = Field(
        default_factory=list
    )

    missing_information: list[str] = Field(
        default_factory=list
    )

    uncertainty: list[str] = Field(
        default_factory=list
    )

    recommendation: str

    preliminary: bool = True

    human_review_required: bool = True


# --------------------------------------------------
# 2. Assessment Coordinator
# --------------------------------------------------

def coordinate_multiagent_assessment(
    claim: dict,
    policy_result: dict,
    policy_finding: dict,
    evidence_finding: dict,
    repair_finding: dict
) -> dict:

    """
    Combine specialist findings without changing
    authoritative claim facts or business-tool results.
    """

    # --------------------------------------------------
    # 3. Preserve missing evidence
    # --------------------------------------------------

    missing = list(
        claim.get("evidence_missing") or []
    )

    # --------------------------------------------------
    # 4. Combine citations
    # --------------------------------------------------

    citations = []

    for finding in [
        policy_finding,
        evidence_finding
    ]:

        citations.extend(
            finding.get("citations", [])
        )

    # Remove duplicate citations.
    unique_citations = {}

    for citation in citations:

        chunk_id = citation.get("chunk_id")

        if chunk_id:
            unique_citations[chunk_id] = citation

    citations = list(
        unique_citations.values()
    )

    # --------------------------------------------------
    # 5. Combine uncertainty
    # --------------------------------------------------

    uncertainty = []

    policy_details = policy_finding.get(
        "finding", {}
    )

    evidence_details = evidence_finding.get(
        "finding", {}
    )

    uncertainty.extend(
        policy_details.get("uncertainty", [])
    )

    uncertainty.extend(
        evidence_details.get("uncertainty", [])
    )

    # --------------------------------------------------
    # 6. Deterministic recommendation
    # --------------------------------------------------

    if not policy_result.get(
        "policy_active_on_date",
        False
    ):

        recommendation = "needs_review"

    elif policy_details.get("conflicts"):

        recommendation = "needs_review"

    elif missing:

        recommendation = "needs_information"

    elif policy_result.get(
        "coverage_result"
    ) != "covered":

        recommendation = "needs_review"

    else:

        recommendation = "ready_for_human_review"

    # --------------------------------------------------
    # 7. Create structured assessment
    # --------------------------------------------------

    assessment = MultiAgentAssessment(
        claim_id=claim["claim_id"],
        claim_status=claim["claim_status"],
        policy_finding=policy_finding,
        evidence_finding=evidence_finding,
        repair_finding=repair_finding,
        policy_result=policy_result,
        citations=citations,
        missing_information=missing,
        uncertainty=uncertainty,
        recommendation=recommendation
    )

    return {
        "ok": True,
        "assessment": assessment.model_dump()
    }