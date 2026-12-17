import time
from datetime import datetime, timezone
from typing import TypedDict, Annotated

import operator

from langgraph.graph import StateGraph, START, END

from knowledgehub.agents.supervisor import supervisor

from knowledgehub.agents.claims_analyst import claims_analyst

from knowledgehub.agents.policy_llm_agent import run_policy_agent

from knowledgehub.agents.evidence_llm_agent import run_evidence_agent

from knowledgehub.agents.repair_specialist import (
    run_repair_specialist
)

from knowledgehub.agents.coordinator_v2 import (
    coordinate_multiagent_assessment
)

from knowledgehub.tools.claims import get_claim_details

from knowledgehub.tools.policy import lookup_policy_coverage
from knowledgehub.config.settings import settings

# ============================================================
# 1. MULTI-AGENT STATE
# ============================================================

class MultiAgentState(TypedDict):

    claim_id: str

    role: str

    claim: dict | None

    policy_result: dict | None

    policy_finding: dict | None

    evidence_finding: dict | None

    repair_finding: dict | None

    coordinated_assessment: dict | None

    next_worker: str

    status: str

    errors: Annotated[
        list[str],
        operator.add
    ]

    execution_trace: Annotated[
        list[dict],
        operator.add
    ]


# ============================================================
# 2. EXECUTION TRACE HELPER
# ============================================================

def make_trace(node, started, status):

    return {
        "node": node,
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        "duration_ms": round(
            (time.perf_counter() - started) * 1000,
            2
        ),
        "status": status
    }


# ============================================================
# 3. SUPERVISOR NODE
# ============================================================

def supervisor_node(state: MultiAgentState):

    started = time.perf_counter()

    decision = supervisor(state)

    return {
        "next_worker": decision["next_worker"],
        "execution_trace": [
            make_trace(
                "supervisor",
                started,
                "success"
            )
        ]
    }


def route_supervisor(state: MultiAgentState):

    return state["next_worker"]


# ============================================================
# 4. CLAIMS ANALYST NODE
# ============================================================

def claims_analyst_node(state: MultiAgentState):

    started = time.perf_counter()

    result = claims_analyst(
        state["claim_id"]
    )

    if not result.get("ok"):

        return {
            "status": "error",
            "errors": [
                result.get(
                    "error_code",
                    "CLAIM_LOOKUP_FAILED"
                )
            ],
            "execution_trace": [
                make_trace(
                    "claims_analyst",
                    started,
                    "error"
                )
            ]
        }

    # Load the complete authoritative record.
    # Do not reconstruct claim facts using Gemini.

    claim_result = get_claim_details(
        state["claim_id"]
    )

    if not claim_result.get("ok"):

        return {
            "status": "error",
            "errors": ["CLAIM_LOOKUP_FAILED"],
            "execution_trace": [
                make_trace(
                    "claims_analyst",
                    started,
                    "error"
                )
            ]
        }

    return {
        "claim": claim_result["claim"],
        "status": "claim_loaded",
        "execution_trace": [
            make_trace(
                "claims_analyst",
                started,
                "success"
            )
        ]
    }


# ============================================================
# 5. POLICY SPECIALIST NODE
# ============================================================

def policy_specialist_node(state: MultiAgentState):

    started = time.perf_counter()

    claim = state["claim"]

    # Deterministic policy tool remains authoritative.
    coverage = lookup_policy_coverage(
        policy_number=claim["policy_number"],
        incident_date=claim["incident_date"],
        damage_type=claim["damage_type"]
    )

    if not coverage.get("ok"):

        return {
            "status": "error",
            "errors": [
                coverage.get(
                    "error_code",
                    "POLICY_CHECK_FAILED"
                )
            ],
            "execution_trace": [
                make_trace(
                    "policy_specialist",
                    started,
                    "error"
                )
            ]
        }

    try:

        result = run_policy_agent(
            claim=claim,
            role=state["role"]
        )

    except Exception:

        return {
            "policy_result": coverage,
            "status": "error",
            "errors": [
                "POLICY_AGENT_EXECUTION_ERROR"
            ],
            "execution_trace": [
                make_trace(
                    "policy_specialist",
                    started,
                    "error"
                )
            ]
        }

    if not result.get("ok"):

        return {
            "policy_result": coverage,
            "status": "error",
            "errors": [
                result.get(
                    "error_code",
                    "POLICY_AGENT_FAILED"
                )
            ],
            "execution_trace": [
                make_trace(
                    "policy_specialist",
                    started,
                    "error"
                )
            ]
        }

    return {
        "policy_result": coverage,
        "policy_finding": result,
        "status": "policy_analyzed",
        "execution_trace": [
            make_trace(
                "policy_specialist",
                started,
                "success"
            )
        ]
    }


# ============================================================
# 6. EVIDENCE SPECIALIST NODE
# ============================================================

def evidence_specialist_node(state: MultiAgentState):

    started = time.perf_counter()

    try:

        result = run_evidence_agent(
            claim=state["claim"],
            role=state["role"]
        )

    except Exception:

        return {
            "status": "error",
            "errors": [
                "EVIDENCE_AGENT_EXECUTION_ERROR"
            ],
            "execution_trace": [
                make_trace(
                    "evidence_specialist",
                    started,
                    "error"
                )
            ]
        }

    if not result.get("ok"):

        return {
            "status": "error",
            "errors": [
                result.get(
                    "error_code",
                    "EVIDENCE_AGENT_FAILED"
                )
            ],
            "execution_trace": [
                make_trace(
                    "evidence_specialist",
                    started,
                    "error"
                )
            ]
        }

    return {
        "evidence_finding": result,
        "status": "evidence_analyzed",
        "execution_trace": [
            make_trace(
                "evidence_specialist",
                started,
                "success"
            )
        ]
    }


# ============================================================
# 7. REPAIR SPECIALIST NODE
# ============================================================

def repair_specialist_node(state: MultiAgentState):

    started = time.perf_counter()

    try:

        result = run_repair_specialist(
            state["claim"]
        )

    except Exception:

        return {
            "status": "error",
            "errors": [
                "REPAIR_AGENT_EXECUTION_ERROR"
            ],
            "execution_trace": [
                make_trace(
                    "repair_specialist",
                    started,
                    "error"
                )
            ]
        }

    if not result.get("ok"):

        return {
            "status": "error",
            "errors": [
                result.get(
                    "error_code",
                    "REPAIR_ESTIMATE_FAILED"
                )
            ],
            "execution_trace": [
                make_trace(
                    "repair_specialist",
                    started,
                    "error"
                )
            ]
        }

    return {
        "repair_finding": result,
        "status": "repair_estimated",
        "execution_trace": [
            make_trace(
                "repair_specialist",
                started,
                "success"
            )
        ]
    }


# ============================================================
# 8. ASSESSMENT COORDINATOR NODE
# ============================================================

def coordinator_node(state: MultiAgentState):

    started = time.perf_counter()

    result = coordinate_multiagent_assessment(
        claim=state["claim"],
        policy_result=state["policy_result"],
        policy_finding=state["policy_finding"],
        evidence_finding=state["evidence_finding"],
        repair_finding=state["repair_finding"]
    )

    if not result.get("ok"):

        return {
            "status": "error",
            "errors": [
                "COORDINATION_FAILED"
            ],
            "execution_trace": [
                make_trace(
                    "assessment_coordinator",
                    started,
                    "error"
                )
            ]
        }

    assessment = result["assessment"]

    return {
        "coordinated_assessment": assessment,
        "status": assessment["recommendation"],
        "execution_trace": [
            make_trace(
                "assessment_coordinator",
                started,
                "success"
            )
        ]
    }


# ============================================================
# 9. BUILD LANGGRAPH
# ============================================================

builder = StateGraph(MultiAgentState)

builder.add_node(
    "supervisor",
    supervisor_node
)

builder.add_node(
    "claims_analyst",
    claims_analyst_node
)

builder.add_node(
    "policy_specialist",
    policy_specialist_node
)

builder.add_node(
    "evidence_specialist",
    evidence_specialist_node
)

builder.add_node(
    "repair_specialist",
    repair_specialist_node
)

builder.add_node(
    "assessment_coordinator",
    coordinator_node
)


# ============================================================
# 10. GRAPH EDGES
# ============================================================

builder.add_edge(
    START,
    "supervisor"
)

builder.add_conditional_edges(
    "supervisor",
    route_supervisor,
    {
        "claims_analyst": "claims_analyst",
        "policy_specialist": "policy_specialist",
        "evidence_specialist": "evidence_specialist",
        "repair_specialist": "repair_specialist",
        "assessment_coordinator": "assessment_coordinator",
        "finish": END
    }
)

builder.add_edge(
    "claims_analyst",
    "supervisor"
)

builder.add_edge(
    "policy_specialist",
    "supervisor"
)

builder.add_edge(
    "evidence_specialist",
    "supervisor"
)

builder.add_edge(
    "repair_specialist",
    "supervisor"
)

builder.add_edge(
    "assessment_coordinator",
    "supervisor"
)


# ============================================================
# 11. COMPILE GRAPH
# ============================================================

multiagent_graph = builder.compile()


# ============================================================
# 12. INITIAL STATE FACTORY
# ============================================================

def create_multiagent_state(
    claim_id: str,
    role: str = "claims_officer"
) -> MultiAgentState:

    return {
        "claim_id": claim_id,
        "role": role,
        "claim": None,
        "policy_result": None,
        "policy_finding": None,
        "evidence_finding": None,
        "repair_finding": None,
        "coordinated_assessment": None,
        "next_worker": "",
        "status": "started",
        "errors": [],
        "execution_trace": []
    }


# ============================================================
# 13. RUNNER
# ============================================================

def run_multiagent_assessment(
    claim_id: str,
    role: str = "claims_officer"
) -> dict:

    initial_state = create_multiagent_state(
        claim_id=claim_id,
        role=role
    )

    result = multiagent_graph.invoke(
        initial_state,
        config={
            "recursion_limit": settings.MAX_GRAPH_STEPS
        }
    )

    return result