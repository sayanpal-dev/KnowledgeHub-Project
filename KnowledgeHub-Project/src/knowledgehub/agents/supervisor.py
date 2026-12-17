from typing import Literal

from pydantic import BaseModel


# --------------------------------------------------
# 1. Allowed workers
# --------------------------------------------------

WorkerName = Literal[
    "claims_analyst",
    "policy_specialist",
    "evidence_specialist",
    "repair_specialist",
    "assessment_coordinator",
    "finish"
]


# --------------------------------------------------
# 2. Structured routing decision
# --------------------------------------------------

class SupervisorDecision(BaseModel):

    next_worker: WorkerName

    reason: str


# --------------------------------------------------
# 3. Supervisor routing
# --------------------------------------------------

def supervisor(state: dict) -> dict:
    """
    Determine which specialist should execute next.

    Routing uses structured state fields,
    not free-form Gemini responses.
    """
    # Stop if a critical error has occurred.
    if state.get("errors"):
    
            return SupervisorDecision(
                next_worker="finish",
                reason="A workflow error requires controlled termination."
            ).model_dump()
    

    # Step 1: Claim facts must be loaded first.
    if state.get("claim") is None:

        return SupervisorDecision(
            next_worker="claims_analyst",
            reason="Authoritative claim facts are required."
        ).model_dump()

    
    # Step 2: Policy Specialist
    if state.get("policy_finding") is None:

        return SupervisorDecision(
            next_worker="policy_specialist",
            reason="Policy interpretation has not been completed."
        ).model_dump()

    # Step 3: Evidence Specialist
    if state.get("evidence_finding") is None:

        return SupervisorDecision(
            next_worker="evidence_specialist",
            reason="Evidence requirements have not been assessed."
        ).model_dump()

    # Step 4: Repair Specialist
    if state.get("repair_finding") is None:

        return SupervisorDecision(
            next_worker="repair_specialist",
            reason="Indicative repair estimation is pending."
        ).model_dump()

    # Step 5: Coordinator
    if state.get("coordinated_assessment") is None:

        return SupervisorDecision(
            next_worker="assessment_coordinator",
            reason="Specialist findings must be consolidated."
        ).model_dump()

    # Step 6: Finish
    return SupervisorDecision(
        next_worker="finish",
        reason="All specialist findings have been consolidated."
    ).model_dump()