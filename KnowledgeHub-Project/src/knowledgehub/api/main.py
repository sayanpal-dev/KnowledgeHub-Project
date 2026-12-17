import json
import logging
import os
import re
import time

from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import (
    FastAPI,
    Header,
    HTTPException,
    Request
)

from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator

from knowledgehub.rag.chain import ask_knowledgehub

from knowledgehub.observability.query_trace import (
    record_query_trace
)

from knowledgehub.observability.app_logger import log_event

from knowledgehub.workflows.assessment_service import (
    run_preliminary_assessment
)

from knowledgehub.review.review_service import (
    submit_review_decision
)

from knowledgehub.review.audit import get_case_audit

from knowledgehub.review.submission_service import (
    submit_claim_for_review
)

from knowledgehub.services.streaming import (
    stream_claim_assessment
)
from knowledgehub.workflows.multiagent_graph import (
    run_multiagent_assessment
)

# ---------------------------------------
# Application
# ---------------------------------------

app = FastAPI(
    title="KnowledgeHub API",
    version="1.0",
    description=(
        "Synthetic motor claims assistant. "
        "All assessments are preliminary and require human review."
    )
)

logger = logging.getLogger("knowledgehub.api")

CLAIM_PATTERN = re.compile(r"^CLM-[0-9]+$")


# ---------------------------------------
# Request schemas
# ---------------------------------------

class KnowledgeQuery(BaseModel):

    question: str = Field(
        min_length=1,
        max_length=2000
    )

    source_types: list[
        Literal["policy", "sop", "historical_claim"]
    ] | None = None

    top_k: int = Field(
        default=5,
        ge=1,
        le=8
    )

    session_id: str | None = Field(
        default=None,
        max_length=128
    )

    retrieval_mode: Literal[
        "dense",
        "hybrid"
    ] = "hybrid"

    role: Literal[
        "claims_officer",
        "claims_reviewer"
    ] = "claims_officer"

    effective_date: str | None = None


class GraphQuery(BaseModel):

    entity: str = Field(
        min_length=1,
        max_length=200
    )


class ReviewDecisionRequest(BaseModel):

    decision: Literal[
        "approve",
        "override",
        "request_more_information"
    ]

    reviewer_id: str = Field(
        min_length=1,
        max_length=100
    )

    reason: str = Field(
        default="",
        max_length=2000
    )

    new_recommendation: Literal[
        "needs_review",
        "needs_information",
        "ready_for_human_review"
    ] | None = None

    @model_validator(mode="after")
    def validate_decision(self):

        if self.decision == "override":

            if not self.reason.strip():
                raise ValueError(
                    "Override requires a reason."
                )

            if not self.new_recommendation:
                raise ValueError(
                    "Override requires a new recommendation."
                )

        if self.decision == "request_more_information":

            if not self.reason.strip():
                raise ValueError(
                    "A reason is required."
                )

        return self


# ---------------------------------------
# Helpers
# ---------------------------------------

def validate_claim_id(claim_id: str):

    if not CLAIM_PATTERN.fullmatch(claim_id):

        raise HTTPException(
            status_code=422,
            detail="Invalid claim ID format."
        )


def check_service_result(result):

    if not isinstance(result, dict):

        raise HTTPException(
            status_code=502,
            detail="Invalid service response."
        )

    if result.get("ok") is False:

        error_code = result.get(
            "error_code",
            "SERVICE_ERROR"
        )

        if error_code in {
            "CLAIM_NOT_FOUND",
            "REVIEW_NOT_FOUND",
            "POLICY_NOT_FOUND"
        }:
            status_code = 404

        elif error_code in {
            "INVALID_INPUT",
            "INVALID_CLAIM_ID",
            "INVALID_REVIEW_DECISION",
            "INVALID_IDEMPOTENCY_KEY"
        }:
            status_code = 422

        elif error_code in {
            "REVIEW_ALREADY_DECIDED",
            "REVIEW_NOT_PAUSED",
            "IDEMPOTENCY_KEY_CONFLICT"
        }:
            status_code = 409

        elif error_code == "PERMISSION_DENIED":
            status_code = 403

        else:
            status_code = 503

        raise HTTPException(
            status_code=status_code,
            detail={"error_code": error_code}
        )

    return result


# ---------------------------------------
# Correlation middleware
# ---------------------------------------

@app.middleware("http")
async def correlation_middleware(
    request: Request,
    call_next
):

    correlation_id = uuid4().hex

    request.state.correlation_id = correlation_id

    started = time.perf_counter()

    try:

        response = await call_next(request)

    except Exception:

        duration_ms = round(
            (time.perf_counter() - started) * 1000,
            2
        )

        log_event(
            event="http_request",
            correlation_id=correlation_id,
            status="error",
            duration_ms=duration_ms,
            details={
                "method": request.method,
                "route": request.scope.get("route").path
                if request.scope.get("route")
                else "unknown"
            }
        )

        logger.exception(
            "Unhandled API exception. correlation_id=%s",
            correlation_id
        )

        response = __import__(
            "fastapi.responses",
            fromlist=["JSONResponse"]
        ).JSONResponse(
            status_code=500,
            content={
                "error_code": "INTERNAL_SERVER_ERROR",
                "correlation_id": correlation_id
            }
        )

    else:

        duration_ms = round(
            (time.perf_counter() - started) * 1000,
            2
        )

        log_event(
            event="http_request",
            correlation_id=correlation_id,
            status=str(response.status_code),
            duration_ms=duration_ms,
            details={
                "method": request.method,
                "route": request.scope.get("route").path
                if request.scope.get("route")
                else "unknown"
            }
        )

    response.headers[
        "X-Correlation-ID"
    ] = correlation_id

    return response


# ---------------------------------------
# Health endpoint
# ---------------------------------------

@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "application": "KnowledgeHub",
        "version": "1.0",
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat()
    }


# ---------------------------------------
# Knowledge query
# ---------------------------------------

@app.post("/knowledge/query")
def knowledge_query(request: KnowledgeQuery):

    # Until authentication exists, do not trust
    # elevated roles supplied in the request body.
    if request.role != "claims_officer":

        raise HTTPException(
            status_code=403,
            detail={
                "error_code": "PERMISSION_DENIED"
            }
        )

    result = ask_knowledgehub(
        question=request.question,
        source_types=request.source_types,
        top_k=request.top_k,
        retrieval_mode=request.retrieval_mode,
        session_id=request.session_id,
        role="claims_officer",
        effective_date=request.effective_date
    )

    check_service_result(result)

    record_query_trace(
        question=request.question,
        filters={
            "source_types": request.source_types,
            "role": "claims_officer",
            "effective_date": request.effective_date,
            "retrieval_mode": request.retrieval_mode
        },
        result=result,
        session_id=request.session_id
    )

    return {
        **result,
        "session_id": request.session_id
    }


# ---------------------------------------
# Preliminary assessment
# ---------------------------------------

@app.post(
    "/claims/{claim_id}/preliminary-assessment"
)
def preliminary_assessment(claim_id: str):

    validate_claim_id(claim_id)

    result = run_preliminary_assessment(
        claim_id=claim_id,
        role="claims_officer"
    )

    if result.get("status") == "error":

        errors = result.get("errors", [])

        if "CLAIM_NOT_FOUND" in errors:

            raise HTTPException(
                status_code=404,
                detail={
                    "error_code": "CLAIM_NOT_FOUND"
                }
            )

        raise HTTPException(
            status_code=503,
            detail={
                "error_code": "ASSESSMENT_FAILED"
            }
        )

    return result


# ---------------------------------------
# Assessment streaming
# ---------------------------------------

@app.get(
    "/claims/{claim_id}/assessment-stream"
)
def assessment_stream(claim_id: str):

    validate_claim_id(claim_id)

    def event_generator():

        for event in stream_claim_assessment(
            claim_id
        ):

            yield (
                f"event: {event['event']}\n"
                f"data: {json.dumps(event)}\n\n"
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


# ---------------------------------------
# Submit for review
# ---------------------------------------

@app.post(
    "/claims/{claim_id}/submit-for-review"
)
def submit_for_review(
    claim_id: str,
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
        max_length=128
    )
):

    validate_claim_id(claim_id)

    result = submit_claim_for_review(
        claim_id=claim_id,
        idempotency_key=idempotency_key
    )

    return check_service_result(result)


# ---------------------------------------
# Reviewer decision
# ---------------------------------------

@app.post("/reviews/{review_id}/decision")
def review_decision(
    review_id: str,
    request: ReviewDecisionRequest
):

    result = submit_review_decision(
        review_id=review_id,
        decision=request.decision,
        reviewer_id=request.reviewer_id,
        reason=request.reason,
        new_recommendation=request.new_recommendation
    )

    return check_service_result(result)


# ---------------------------------------
# Case audit
# ---------------------------------------

@app.get("/cases/{case_id}/audit")
def case_audit(case_id: str):

    validate_claim_id(case_id)

    result = get_case_audit(case_id)

    return check_service_result(result)

@app.post("/claims/{claim_id}/multiagent-assessment")
def multiagent_assessment(claim_id: str):

    validate_claim_id(claim_id)

    result = run_multiagent_assessment(
        claim_id=claim_id,
        role="claims_officer"
    )

    if result.get("status") == "error" or result.get("errors"):

        errors = result["errors"]

        if "CLAIM_NOT_FOUND" in errors:
            raise HTTPException(
                status_code=404,
                detail={
                    "error_code": "CLAIM_NOT_FOUND"
                }
            )

        raise HTTPException(
            status_code=503,
            detail={
                "error_code": "MULTIAGENT_ASSESSMENT_FAILED",
                "errors": errors
            }
        )

    return {
        "claim_id": result["claim_id"],
        "status": result["status"],
        "policy_result": result["policy_result"],
        "policy_finding": result["policy_finding"],
        "evidence_finding": result["evidence_finding"],
        "repair_finding": result["repair_finding"],
        "coordinated_assessment": result["coordinated_assessment"],
        "execution_trace": result["execution_trace"],
        "preliminary": True,
        "human_review_required": True
    }