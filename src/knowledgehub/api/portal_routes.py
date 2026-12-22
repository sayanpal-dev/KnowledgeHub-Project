"""Portal routes for HTTP Basic Auth, claims listing, knowledge documents, and review workflows."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel

from knowledgehub.tools.claims import get_claim_details

router = APIRouter()
security = HTTPBasic()

_USERS: dict[str, dict[str, Any]] = {
    "officer": {"username": "officer", "password": "officer123", "role": "claims_officer"},
    "reviewer": {"username": "reviewer", "password": "reviewer123", "role": "claims_reviewer"},
    "admin": {"username": "admin", "password": "admin123", "role": "claims_reviewer"},
}

_REVIEWS: list[dict[str, Any]] = []


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _verify_basic_auth(credentials: HTTPBasicCredentials = Depends(security)) -> dict[str, Any]:
    user = _USERS.get(credentials.username)
    if not user or user["password"] != credentials.password:
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    return user


class ReviewDecisionBody(BaseModel):
    decision: str
    reason: str = ""
    new_recommendation: str | None = None
    missing_items: list[str] = []
    sanctioned_amount: float | None = None


@router.get("/auth/me")
def auth_me(user: dict[str, Any] = Depends(_verify_basic_auth)) -> dict[str, Any]:
    return {"username": user["username"], "role": user["role"]}


@router.get("/claims/list/all")
#Retrieve the available synthetic claims
def list_all_claims() -> dict[str, Any]:
    claims_path = Path("data/synthetic_db/claims.json")
    if claims_path.exists():
        data = json.loads(claims_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return {"claims": data}
        if isinstance(data, dict) and "claims" in data:
            return {"claims": data["claims"]}
    return {"claims": []}

@router.get("/knowledge/documents")
#List available knowledge documents

def list_knowledge_documents() -> dict[str, Any]:
    raw_dir = Path("data/raw")
    synth_dir = Path("data/synthetic_db")
    return {
        "policies": sorted(p.name for p in (raw_dir / "policies").glob("*.pdf")) if (raw_dir / "policies").exists() else [],
        "historical_claims": sorted(p.name for p in (raw_dir / "historical_claims").glob("*.pdf")) if (raw_dir / "historical_claims").exists() else [],
        "sops": sorted(p.name for p in (raw_dir / "sops").glob("*.pdf")) if (raw_dir / "sops").exists() else [],
        "synthetic_db": sorted(p.name for p in synth_dir.glob("*.json")) if synth_dir.exists() else [],
    }

@router.get("/claims/my-reviews")
def get_my_reviews(user: dict[str, Any] = Depends(_verify_basic_auth)) -> list[dict[str, Any]]:
    return [r for r in _REVIEWS if r.get("submitted_by") == user["username"]]


@router.get("/reviews/pending")
def get_pending_reviews() -> list[dict[str, Any]]:
    return [r for r in _REVIEWS if r.get("status") == "pending_review"]


@router.post("/reviews/{review_id}/decision")
def decide_review(review_id: str, payload: ReviewDecisionBody) -> dict[str, Any]:
    status_map = {
        "approve": "approved_for_next_step",
        "override": "overridden",
        "request_more_information": "needs_information",
    }
    for rev in _REVIEWS:
        if rev["review_id"] == review_id:
            final_status = status_map.get(payload.decision, "approved_for_next_step")
            rev["status"] = final_status
            rev["reviewer_remarks"] = payload.reason
            rev["sanctioned_amount"] = payload.sanctioned_amount
            if payload.new_recommendation:
                rev["ai_recommendation"] = payload.new_recommendation
            return {"final_status": final_status, "sanctioned_amount": payload.sanctioned_amount}
    raise HTTPException(status_code=404, detail=f"Review {review_id} not found.")


@router.post("/claims/{claim_id}/submit-for-review")
def submit_claim_for_review_portal(claim_id: str, user: dict[str, Any] = Depends(_verify_basic_auth)) -> dict[str, Any]:
    claim = get_claim_details(claim_id)
    if not claim or claim.get("error"):
        return {"status": "error", "errors": [f"Claim {claim_id} not found."]}
    review_id = f"REV-{uuid.uuid4().hex[:8].upper()}"
    rec = "ready_for_human_review"
    _REVIEWS.insert(
        0,
        {
            "review_id": review_id,
            "claim_id": claim_id,
            "ai_recommendation": rec,
            "rationale": f"Preliminary assessment for {claim_id} ({claim.get('damage_type', 'motor')}).",
            "status": "pending_review",
            "reviewer_remarks": None,
            "sanctioned_amount": None,
            "submitted_by": user["username"],
            "created_at": _now_iso(),
        },
    )
    return {"review_id": review_id, "ai_recommendation": rec, "status": "pending_review"}
