import hashlib
import json
import logging
import os
import re
import secrets
import sqlite3
import time
from pathlib import Path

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
# Application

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

# Request schemas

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

# Helpers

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

# Correlation middleware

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

# Health endpoint

@app.get("/health")

#Checks whether FastAPI application is running
def health_check():

    return {
        "status": "healthy",
        "application": "KnowledgeHub",
        "version": "1.0",
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat()
    }

# Knowledge query

@app.post("/knowledge/query")

#Handles RAG-based questions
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

    question_text = request.question
    claim_match = re.search(r"(?:CLM|CLAIM)-(\d+)", question_text, re.IGNORECASE)
    if claim_match:
        from knowledgehub.tools.claims import get_claim_details

        cid = f"CLM-{claim_match.group(1)}"
        claim_data = get_claim_details(cid)
        if claim_data and not claim_data.get("error"):
            question_text = (
                f"{question_text}\n\n"
                f"[Authoritative Claim Record {cid}: {json.dumps(claim_data)}]"
            )

    result = ask_knowledgehub(
        question=question_text,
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

# Preliminary assessment

@app.post(
    "/claims/{claim_id}/preliminary-assessment"
)
#Generates a preliminary claim assessment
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

# Assessment streaming

@app.get(
    "/claims/{claim_id}/assessment-stream"
)
#Stream assessment events to the frontend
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

# Submit for review

@app.post(
    "/claims/{claim_id}/submit-for-review"
)
#Submit a claim for human review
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

# Reviewer decision

@app.post("/reviews/{review_id}/decision")

#Process a human reviewer's decision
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

# Case audit

@app.get("/cases/{case_id}/audit")

#Retrieve the audit history of a claim
def case_audit(case_id: str):

    validate_claim_id(case_id)

    result = get_case_audit(case_id)

    return check_service_result(result)

@app.post("/claims/{claim_id}/multiagent-assessment")

#Connect the API to multi agent workflow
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


class AuthSignUpRequest(BaseModel):
# Sign-up page
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=4, max_length=128)
    role: Literal["claims_officer", "claims_reviewer"]
    full_name: str | None = Field(default=None, max_length=128)


class AuthSignInRequest(BaseModel):
#Sign-in page

    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=4, max_length=128)
    role: Literal["claims_officer", "claims_reviewer"] | None = None


def _get_auth_db() -> sqlite3.Connection:
    db_path = Path(os.getenv("AUTH_DB_PATH", "data/processed/users.sqlite"))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT,
            role TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn

def _hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return f"{salt}${digest}"


def _verify_password(password: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return secrets.compare_digest(actual, expected)


@app.post("/auth/signup")

#Register a new user
def auth_signup(req: AuthSignUpRequest):
    username = req.username.strip().lower()
    conn = _get_auth_db()
    try:
        existing = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if existing:
            raise HTTPException(
                status_code=409,
                detail={"error_code": "USERNAME_EXISTS", "message": "Username is already registered."},
            )
        password_hash = _hash_password(req.password)
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO users (username, full_name, role, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (username, (req.full_name or "").strip() or username, req.role, password_hash, now),
        )
        conn.commit()
        return {
            "status": "ok",
            "user": {
                "username": username,
                "full_name": (req.full_name or "").strip() or username,
                "role": req.role,
            },
            "token": secrets.token_urlsafe(24),
        }
    finally:
        conn.close()


@app.post("/auth/signin")

#Authenticate an existing user
def auth_signin(req: AuthSignInRequest):
    username = req.username.strip().lower()
    conn = _get_auth_db()
    try:
        row = conn.execute(
            "SELECT username, full_name, role, password_hash FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if not row or not _verify_password(req.password, row["password_hash"]):
            raise HTTPException(
                status_code=401,
                detail={"error_code": "INVALID_CREDENTIALS", "message": "Invalid username or password."},
            )
        if req.role and row["role"] != req.role:
            raise HTTPException(
                status_code=403,
                detail={
                    "error_code": "ROLE_MISMATCH",
                    "message": f"Account is registered as '{row['role']}', not '{req.role}'.",
                },
            )
        return {
            "status": "ok",
            "user": {
                "username": row["username"],
                "full_name": row["full_name"] or row["username"],
                "role": row["role"],
            },
            "token": secrets.token_urlsafe(24),
        }
    finally:
        conn.close()


@app.get("/chroma/documents")
#Inspect documents indexed at chroma db

def get_chroma_documents(limit: int = 20, collection: str | None = None):
    """Fetch indexed documents and metadata directly from chroma_db/chroma.sqlite3."""
    db_path = Path(os.getenv("CHROMA_DB_PATH", "chroma_db/chroma.sqlite3"))
    if not db_path.exists():
        raise HTTPException(
            status_code=404,
            detail={"error_code": "CHROMA_DB_NOT_FOUND", "path": str(db_path)},
        )

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        collections = [
            dict(row)
            for row in conn.execute("SELECT id, name FROM collections").fetchall()
        ]
        query = (
            "SELECT e.id, e.embedding_id, "
            "MAX(CASE WHEN em.key = 'chroma:document' THEN em.string_value END) AS document, "
            "MAX(CASE WHEN em.key = 'source_type' THEN em.string_value END) AS source_type, "
            "MAX(CASE WHEN em.key = 'doc_id' THEN em.string_value END) AS doc_id "
            "FROM embeddings e "
            "LEFT JOIN embedding_metadata em ON e.id = em.id "
        )
        params: list = []
        if collection:
            query += (
                "JOIN segments s ON e.segment_id = s.id "
                "JOIN collections c ON s.collection = c.id "
                "WHERE c.name = ? "
            )
            params.append(collection)
        query += "GROUP BY e.id, e.embedding_id ORDER BY e.id LIMIT ?"
        params.append(max(1, min(limit, 200)))

        rows = [dict(row) for row in conn.execute(query, params).fetchall()]
        return {
            "db_path": str(db_path),
            "collections": collections,
            "count": len(rows),
            "documents": rows,
        }
    finally:
        conn.close()


from knowledgehub.api.portal_routes import router as portal_router  # noqa: E402

app.include_router(portal_router)
