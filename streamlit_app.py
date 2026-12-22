"""KnowledgeHub V2 | Northstar Assurance - Claims Intelligence Cockpit.
Run: python -m streamlit run streamlit_app1.py
Backend: python -m uvicorn knowledgehub.api.main:app --reload
"""
import json
import os
from html import escape
from uuid import uuid4

import requests
import streamlit as st

st.set_page_config(
    page_title="KnowledgeHub | Claims Intelligence",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)
API = os.getenv("KNOWLEDGEHUB_API_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = (4, 120)

st.markdown( #CSS Styling
    """<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');
:root{--ink:#0f172a;--muted:#475569;--teal:#0b968b;--line:#cbd5e1;--surface:#ffffff;}
html,body,[data-testid="stApp"]{font-family:'DM Sans',sans-serif;color:var(--ink);background:#f8fafc}
.block-container{max-width:1280px;padding:1.75rem 2rem 3.5rem}
h1,h2,h3{font-family:'Manrope',sans-serif;letter-spacing:-.03em;color:var(--ink)!important}
[data-testid="stMain"] [data-testid="stMarkdownContainer"],
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] li,
[data-testid="stChatMessage"],
[data-testid="stChatMessage"] *,
[data-testid="stCaptionContainer"],
[data-testid="stExpander"] summary,
[data-testid="stExpander"] p,
[data-testid="stMain"] label{color:var(--ink)!important}
[data-testid="stMain"] [data-testid="stAlert"] p,[data-testid="stMain"] [data-testid="stAlert"] span,[data-testid="stMain"] [data-testid="stAlert"] [data-testid="stMarkdownContainer"] p{color:#f8fafc!important}
[data-testid="stSidebar"]{background:#0f172a!important;border-right:1px solid #1e293b}
[data-testid="stSidebar"] *{color:#f8fafc!important}
[data-testid="stSidebar"] [data-testid="stRadio"] label{padding:10px 12px;border-radius:10px}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{background:#1e293b}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){background:#0b968b!important}
[data-testid="stSidebar"] button{background:#1e293b!important;color:#f8fafc!important;border:1px solid #475569!important}
[data-testid="stSidebar"] button:hover{background:#334155!important}
[data-testid="stSidebar"] hr{border-color:#334155}
.kh-brand{padding:12px 4px 18px}.kh-brand .eyebrow{font-size:10px;font-weight:800;letter-spacing:.18em;color:#5eead4!important}
.kh-brand .name{font:800 24px 'Manrope',sans-serif;color:#ffffff!important;margin:8px 0 4px}
.kh-brand .tag{color:#cbd5e1!important;font-size:12px}
.kh-hero{padding:28px 32px;border-radius:18px;background:linear-gradient(115deg,#0f172a 0%,#134e4a 100%);margin-bottom:22px}
.kh-eyebrow{color:#5eead4!important;font-size:11px;font-weight:800;letter-spacing:.16em;margin-bottom:8px}
.kh-title{font:800 clamp(24px,2.8vw,36px)/1.2 'Manrope',sans-serif;color:#ffffff!important;margin-bottom:8px}
.kh-sub{color:#e2e8f0!important;font-size:14px;line-height:1.65;max-width:720px}
.kh-section{font:800 18px 'Manrope',sans-serif;margin:22px 0 12px;color:var(--ink)}
.kh-card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:20px;margin:4px 0 12px}
.kh-kicker{font-size:10px;font-weight:800;letter-spacing:.14em;color:#0f766e!important;margin-bottom:10px}
.kh-card-title{font:800 17px 'Manrope',sans-serif;color:var(--ink)!important;margin-bottom:6px}
.kh-card-text{font-size:13px;line-height:1.6;color:var(--muted)!important}
.kh-pill{display:inline-block;background:#ccfbf1;color:#115e59!important;border-radius:99px;padding:5px 12px;font-size:11px;font-weight:800;margin-top:10px}
.kh-pill.amber{background:#fef3c7;color:#92400e!important}.kh-pill.blue{background:#dbeafe;color:#1e40af!important}
.kh-note{background:#1e293b;border:1px solid #334155;border-radius:12px;padding:14px;color:#e2e8f0!important;font-size:12px;line-height:1.6;margin-top:16px}
.kh-note strong{color:#5eead4!important;font-size:10px;letter-spacing:.1em}
[data-testid="stMetric"]{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:16px}
[data-testid="stMetricLabel"]{color:var(--muted)!important}[data-testid="stMetricValue"]{color:var(--ink)!important;font-weight:800}
[data-testid="stForm"],[data-testid="stExpander"],[data-testid="stChatMessage"]{background:var(--surface);border:1px solid var(--line);border-radius:12px}
[data-testid="stChatMessage"]{padding:12px 16px;margin-bottom:10px}
input,textarea,[data-testid="stChatInput"] textarea{background:#ffffff!important;color:#0f172a!important;border:1px solid #cbd5e1!important}
code{background:#f1f5f9!important;color:#0f172a!important;padding:2px 6px;border-radius:6px;border:1px solid #e2e8f0;font-weight:600}
[data-testid="stBottom"],[data-testid="stBottom"]>div{background:var(--bg)!important;border-top:none!important}
[data-testid="stChatInput"]{background:#ffffff!important;border:1px solid #cbd5e1!important;border-radius:12px!important;box-shadow:0 1px 3px rgba(15,23,42,0.06)!important}
[data-testid="stChatInput"] textarea{border:none!important}
[data-testid="stChatInput"] textarea::placeholder{color:#0f172a!important;opacity:0.75!important}
[data-testid="stButton"] button,[data-testid="stFormSubmitButton"] button,[data-testid="stDownloadButton"] button{border-radius:10px;font-weight:700;min-height:40px;background:#ffffff;color:#0f172a;border:1px solid #cbd5e1}
[data-testid="stButton"] button[kind="primary"],[data-testid="stFormSubmitButton"] button[kind="primary"]{background:var(--teal)!important;border-color:var(--teal)!important;color:#ffffff!important}
[data-testid="stTabs"] button[role="tab"]{font-weight:700;color:var(--muted)!important}
[data-testid="stTabs"] button[aria-selected="true"]{color:var(--teal)!important}
.kh-footer{text-align:center;color:var(--muted)!important;font-size:10px;letter-spacing:.12em;padding-top:36px}
</style>""",
    unsafe_allow_html=True,
)


def html(markup):
    st.markdown(markup, unsafe_allow_html=True)


def header(eyebrow, title, subtitle):
    html(
        f'<div class="kh-hero"><div class="kh-eyebrow">{escape(eyebrow)}</div>'
        f'<div class="kh-title">{escape(title)}</div>'
        f'<div class="kh-sub">{escape(subtitle)}</div></div>'
    )


def section(title):
    html(f'<div class="kh-section">{escape(title)}</div>')


def card(number, label, title, description, badge_text):
    html(
        f'<div class="kh-card"><div class="kh-kicker">{escape(number)} / {escape(label)}</div>'
        f'<div class="kh-card-title">{escape(title)}</div>'
        f'<div class="kh-card-text">{escape(description)}</div>'
        f'<span class="kh-pill">{escape(badge_text)}</span></div>'
    )


def badge(status):
    status = str(status or "unknown")
    tone = (
        "amber"
        if status in ("needs_information", "needs_review", "pending_review")
        else "blue"
        if status in ("error", "failed")
        else ""
    )
    html(f'<span class="kh-pill {tone}">{escape(status.replace("_", " ").title())}</span>')


def show_list(title, items):
    st.markdown(f"**{title}**")
    if not items:
        st.caption("No items reported.")
    for item in items or []:
        st.write(f"• {item}")


def api_request(method, path, payload=None, headers=None):
    try:
        response = requests.request(method, f"{API}{path}", json=payload, headers=headers, timeout=TIMEOUT)
        try:
            body = response.json()
        except ValueError:
            body = {"detail": response.text[:500]}
        if not response.ok:
            detail = body.get("detail", body) if isinstance(body, dict) else body
            return None, f"HTTP {response.status_code}: {detail}"
        return body, None
    except requests.exceptions.RequestException as exc:
        return None, f"API unavailable: {type(exc).__name__}. Confirm FastAPI is running at {API}."


def citations(items):
    if not items:
        st.info("No citations returned.")
    for index, item in enumerate(items or [], 1):
        with st.expander(f"{index:02d} · {item.get('document_id', 'Unknown')} · {item.get('chunk_id', '')}"):
            st.caption(f"Page: {item.get('page', 'N/A')} | Source: {item.get('source_type', 'N/A')}")
            if item.get("content"):
                st.write(item["content"])


def money(value):
    try:
        return f"₹{float(value):,.0f}" if value is not None else "N/A"
    except (ValueError, TypeError):
        return "N/A"


DEFAULTS = {
    "assessment_result_data": None,
    "multiagent_result_data": None,
    "audit_result_data": None,
    "last_review_data": None,
    "active_review_id": "",
    "active_idempotency_key": "",
    "chat_messages_data": [],
    "auth_user": None,
    "auth_token": None,
}
for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value
if "chat_session_id" not in st.session_state:
    st.session_state["chat_session_id"] = f"ui-{uuid4().hex}"

ROLE_LABELS = {
    "Claims Officer": "claims_officer",
    "Claim Reviewer": "claims_reviewer",
}
ROLE_DISPLAY = {v: k for k, v in ROLE_LABELS.items()}

if not st.session_state.get("auth_user"):
    _, center_col, _ = st.columns([1, 1.4, 1])
    with center_col:
        header(
            "NORTHSTAR ASSURANCE",
            "KnowledgeHub",
            "Sign in or create an account to access your role-based claims workspace.",
        )
        signin_tab, signup_tab = st.tabs(["Sign in", "Sign up"])
        with signin_tab:
            with st.form("signin_form"):
                si_user = st.text_input("Username", key="si_username").strip()
                si_pass = st.text_input("Password", type="password", key="si_password")
                si_role_label = st.selectbox("Role", list(ROLE_LABELS.keys()), key="si_role")
                si_submit = st.form_submit_button("Sign in", type="primary", use_container_width=True)
            if si_submit:
                if not si_user or not si_pass:
                    st.warning("Enter both username and password.")
                else:
                    res, err = api_request(
                        "POST",
                        "/auth/signin",
                        payload={
                            "username": si_user,
                            "password": si_pass,
                            "role": ROLE_LABELS[si_role_label],
                        },
                    )
                    if err:
                        st.error(err)
                    else:
                        st.session_state["auth_user"] = res["user"]
                        st.session_state["auth_token"] = res.get("token")
                        st.rerun()
        with signup_tab:
            with st.form("signup_form"):
                su_name = st.text_input("Full name (optional)", key="su_fullname").strip()
                su_user = st.text_input("Username", key="su_username").strip()
                su_pass = st.text_input("Password", type="password", key="su_password")
                su_role_label = st.selectbox("Role", list(ROLE_LABELS.keys()), key="su_role")
                su_submit = st.form_submit_button("Create account", type="primary", use_container_width=True)
            if su_submit:
                if len(su_user) < 3 or len(su_pass) < 4:
                    st.warning("Username must be at least 3 characters and password at least 4 characters.")
                else:
                    res, err = api_request(
                        "POST",
                        "/auth/signup",
                        payload={
                            "username": su_user,
                            "password": su_pass,
                            "role": ROLE_LABELS[su_role_label],
                            "full_name": su_name or None,
                        },
                    )
                    if err:
                        st.error(err)
                    else:
                        st.session_state["auth_user"] = res["user"]
                        st.session_state["auth_token"] = res.get("token")
                        st.rerun()
    st.stop()

current_user = st.session_state["auth_user"]
current_role = current_user.get("role", "claims_officer")

if current_role == "claims_reviewer":
    AVAILABLE_PAGES = ["Overview", "Officer decisions", "Review desk", "Audit trail"]
else:
    AVAILABLE_PAGES = ["Overview", "Claim assessment", "Multi-Agent Assessment", "Knowledge assistant"]

with st.sidebar:
    html(
        '<div class="kh-brand"><div class="eyebrow">NORTHSTAR ASSURANCE</div>'
        '<div class="name">✦ KnowledgeHub</div>'
        '<div class="tag">Multi-Agent Claims Intelligence</div></div>'
    )
    st.caption(f"Signed in as **{current_user.get('full_name', current_user.get('username'))}**")
    st.caption(f"Role: **{ROLE_DISPLAY.get(current_role, current_role)}**")
    if st.button("Sign out", use_container_width=True):
        st.session_state["auth_user"] = None
        st.session_state["auth_token"] = None
        st.rerun()
    st.divider()
    page = st.radio(
        "Workspace",
        AVAILABLE_PAGES,
        label_visibility="collapsed",
        key="navigation_widget",
    )
    st.divider()
    st.caption("CONNECTED SERVICE")
    st.code(API, language=None)
    if st.button("↻ Check connection", use_container_width=True):
        _, error = api_request("GET", "/health")
        if error:
            st.error("API Offline")
        else:
            st.success("API Online")
    html(
        '<div class="kh-note"><strong>SYNTHETIC DATA ONLY</strong><br><br>'
        "All coverage outcomes and estimates are preliminary.<br><br>"
        "Human review is required. No claim settlement actions are available.</div>"
    )

if page == "Overview":
    header(
        "INTELLIGENT CLAIMS OPERATIONS",
        "Clarity for every claim.",
        "An evidence-grounded, multi-agent workspace for preliminary assessments, policy intelligence and human review.",
    )
    _, error = api_request("GET", "/health")
    for col, label, value in zip(
        st.columns(4),
        ["API Status", "Assessment", "Intelligence", "Data"],
        [
            "Offline" if error else "Online",
            "Human Review",
            "Audit & Review" if current_role == "claims_reviewer" else "Multi-Agent",
            "Synthetic",
        ],
    ):
        col.metric(label, value)
    section("Your workflow")
    a, b, c = st.columns(3)
    with a:
        card("01", "UNDERSTAND", "Find authoritative evidence", "Ask grounded questions and inspect exact source chunks before acting.", "Cited RAG")
    with b:
        card("02", "ASSESS", "Run specialist analysis", "A supervisor coordinates policy, evidence and repair specialists.", "Multi-Agent")
    with c:
        card("03", "REVIEW", "Keep humans in control", "Submit review requests, record decisions and inspect the audit timeline.", "Human Review")
    section("Quick start")
    if current_role == "claims_reviewer":
        st.info("Select **Review desk** and enter **CLM-1004** to submit or record a human review decision.")
    else:
        st.info("Select **Multi-Agent Assessment** and enter **CLM-1004** to see the specialist workflow.")

elif page == "Claim assessment":
    header(
        "CLAIMS WORKBENCH",
        "Preliminary assessment",
        "Retrieve authoritative claim facts, deterministic coverage results and cited evidence.",
    )
    with st.form("claim_assessment_form"):
        a, b = st.columns([3, 1])
        claim_id = a.text_input("Claim ID", value="CLM-1004", key="assessment_claim_widget").strip()
        run = b.form_submit_button("Run assessment", type="primary", use_container_width=True)
    if run:
        if not claim_id:
            st.warning("Enter a claim ID.")
        else:
            with st.spinner("Running controlled assessment..."):
                data, error = api_request("POST", f"/claims/{claim_id}/preliminary-assessment")
            if error:
                st.error(error)
            else:
                st.session_state["assessment_result_data"] = data
    data = st.session_state.get("assessment_result_data")
    if data:
        estimate = data.get("estimate") or {}
        for col, label, value in zip(
            st.columns(4),
            ["Claim", "Policy", "Coverage", "Estimate"],
            [
                data.get("claim_id", "N/A"),
                str(data.get("policy_status") or "unknown").title(),
                str(data.get("coverage_result") or "unknown").replace("_", " ").title(),
                money(estimate.get("total")),
            ],
        ):
            col.metric(label, value)
        section("Assessment outcome")
        badge(data.get("status"))
        st.write(data.get("recommendation", "Human review required."))
        if data.get("missing_information"):
            st.warning("Missing information: " + ", ".join(map(str, data["missing_information"])))
        tab1, tab2 = st.tabs(["Report", "Evidence"])
        with tab1:
            report = data.get("preliminary_report") or {}
            st.subheader("Assessment summary")
            st.write(report.get("summary", "No summary available."))
            st.info(report.get("uncertainty", "Human review required before progression."))
            if estimate:
                st.subheader("Indicative cost breakdown")
                st.dataframe(estimate.get("line_items", []), use_container_width=True, hide_index=True)
        with tab2:
            citations(data.get("citations", []))

elif page == "Multi-Agent Assessment":
    header(
        "SUPERVISED MULTI-AGENT INTELLIGENCE",
        "Multi-Agent Assessment",
        "A deterministic supervisor coordinates specialized workers for policy interpretation, evidence requirements and repair estimation.",
    )
    with st.form("multiagent_assessment_form"):
        a, b = st.columns([3, 1])
        claim_id = a.text_input("Claim ID", value="CLM-1004", key="multiagent_claim_widget").strip()
        run = b.form_submit_button("Run Multi-Agent Assessment", type="primary", use_container_width=True)
    if run:
        if not claim_id:
            st.warning("Enter a claim ID.")
        else:
            with st.spinner("Supervisor coordinating specialist agents..."):
                data, error = api_request("POST", f"/claims/{claim_id}/multiagent-assessment")
            if error:
                st.error(error)
            else:
                st.session_state["multiagent_result_data"] = data
    data = st.session_state.get("multiagent_result_data")
    if data:
        assessment = data.get("coordinated_assessment") or {}
        policy = data.get("policy_result") or {}
        policy_agent, evidence_agent, repair_agent = (
            data.get(k) or {} for k in ("policy_finding", "evidence_finding", "repair_finding")
        )
        policy_finding, evidence_finding, repair_finding = (
            a.get("finding") or {} for a in (policy_agent, evidence_agent, repair_agent)
        )
        for col, label, value in zip(
            st.columns(4),
            ["Claim", "Coverage", "Estimate", "Specialists"],
            [
                data.get("claim_id", "N/A"),
                str(policy.get("coverage_result") or "unknown").replace("_", " ").title(),
                money(repair_finding.get("total")),
                "3",
            ],
        ):
            col.metric(label, value)
        section("Coordinated Preliminary Assessment")
        badge(data.get("status"))
        st.info("All findings are preliminary. Human review is required before claim progression.")
        if assessment.get("missing_information"):
            st.warning("Missing information: " + ", ".join(map(str, assessment["missing_information"])))
        if assessment.get("uncertainty"):
            with st.expander("Assessment uncertainty"):
                show_list("Uncertainty reported by specialists", assessment["uncertainty"])
        tab1, tab2, tab3 = st.tabs(
            ["Policy Specialist", "Evidence Specialist", "Repair Specialist"]
        )
        with tab1:
            st.subheader("Gemini Policy Interpretation")
            st.caption("This specialist interprets retrieved policy passages but cannot override deterministic coverage.")
            for title, key in [
                ("Applicable clauses", "applicable_clauses"),
                ("Exclusions", "exclusions"),
                ("Potential conflicts", "conflicts"),
                ("Uncertainty", "uncertainty"),
            ]:
                show_list(title, policy_finding.get(key, []))
            section("Policy Citations")
            citations(policy_agent.get("citations", []))
        with tab2:
            st.subheader("Evidence Requirements Analysis")
            st.caption("Gemini interprets SOP requirements. Recorded evidence facts remain authoritative.")
            show_list("Required evidence", evidence_finding.get("required_evidence", []))
            st.markdown("**Evidence present**")
            if evidence_finding.get("present_evidence"):
                for item in evidence_finding["present_evidence"]:
                    st.success(item)
            else:
                st.caption("No evidence items reported.")
            st.markdown("**Evidence missing**")
            if evidence_finding.get("missing_evidence"):
                for item in evidence_finding["missing_evidence"]:
                    st.warning(item)
            else:
                st.success("No missing evidence recorded.")
            st.subheader("Next Process Step")
            st.info(evidence_finding.get("next_process_step", "Human review required."))
            show_list("Uncertainty", evidence_finding.get("uncertainty", []))
            section("SOP Citations")
            citations(evidence_agent.get("citations", []))
        with tab3:
            st.subheader("Deterministic Repair Estimate")
            st.caption("Amounts come from the synthetic rate card. Gemini does not calculate or modify these totals.")
            st.metric("Indicative Total", money(repair_finding.get("total")))
            for col, label, key in zip(st.columns(3), ["Parts", "Labour", "Tax"], ["parts", "labour", "tax"]):
                col.metric(label, money(repair_finding.get(key, 0)))
            st.write(repair_finding.get("explanation", ""))
            st.dataframe(repair_finding.get("line_items", []), use_container_width=True, hide_index=True)
            show_list("Assumptions", repair_finding.get("assumptions", []))
        section("Human Review Requirement")
        st.warning("This assessment does not automatically create a review request. Use the Review Desk to initiate the existing human-review workflow.")

elif page == "Knowledge assistant":
    header(
        "GROUNDED KNOWLEDGE",
        "Ask with confidence.",
        "Answers from indexed policies and SOPs, with citations and explicit abstention.",
    )
    with st.expander("Retrieval settings"):
        a, b, c = st.columns(3)
        mode = a.selectbox("Retrieval mode", ["dense", "hybrid"], key="retrieval_mode_widget")
        sources = b.multiselect(
            "Sources", ["policy", "sop", "historical_claim"], default=["policy", "sop"], key="retrieval_sources_widget"
        )
        top_k = c.slider("Top passages", 1, 8, 5, key="retrieval_topk_widget")
    for entry in st.session_state["chat_messages_data"]:
        with st.chat_message(entry["role"]):
            st.write(entry["text"])
            if entry.get("citations"):
                with st.expander("View citations"):
                    citations(entry["citations"])
    question = st.chat_input("Ask about motor claims, policy wording, or evidence...", key="knowledge_chat_widget")
    if question:
        st.session_state["chat_messages_data"].append({"role": "user", "text": question})
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant"):
            with st.spinner("Retrieving grounded evidence..."):
                payload = {
                    "question": question,
                    "source_types": sources or None,
                    "top_k": top_k,
                    "session_id": st.session_state["chat_session_id"],
                    "retrieval_mode": mode,
                    "role": "claims_officer",
                    "effective_date": None,
                }
                data, error = api_request("POST", "/knowledge/query", payload)
            if error:
                st.error(error)
            else:
                answer = data.get("answer", "No answer returned.")
                st.write(answer)
                if data.get("abstained"):
                    st.caption("KnowledgeHub abstained because evidence was insufficient.")
                if data.get("citations"):
                    with st.expander("View citations"):
                        citations(data["citations"])
                st.session_state["chat_messages_data"].append(
                    {"role": "assistant", "text": answer, "citations": data.get("citations", [])}
                )

elif page == "Officer decisions":
    header(
        "CLAIMS OFFICER",
        "Officer decisions",
        "View the assessment decision made by the Claims Officer before approving or overriding.",
    )
    with st.form("officer_decision_form"):
        claim_id = st.text_input("Claim ID", value="CLM-1004", key="officer_decision_claim_widget")
        check = st.form_submit_button("Check decision", type="primary", use_container_width=True)
    if check:
        if not claim_id.strip():
            st.error("Claim ID is required.")
        else:
            with st.spinner("Fetching Claims Officer decision..."):
                data, error = api_request("POST", f"/claims/{claim_id.strip()}/preliminary-assessment")
            if error:
                st.error(error)
            else:
                st.session_state["officer_decision_data"] = data
    officer_data = st.session_state.get("officer_decision_data")
    if officer_data:
        st.metric("Claim ID", officer_data.get("claim_id", "N/A"))
        st.write("**Decision:**", officer_data.get("status", "N/A"))
        badge(officer_data.get("status"))
        if officer_data.get("recommendation"):
            st.write(officer_data.get("recommendation"))

elif page == "Review desk":
    header(
        "HUMAN OVERSIGHT",
        "Review decisions",
        "Create a traceable review request or record a human decision. Progression is not claim settlement.",
    )
    tab1, tab2 = st.tabs(["Submit for review", "Record decision"])
    with tab1:
        with st.form("submit_review_form"):
            claim_id = st.text_input("Claim ID", value="CLM-1004", key="review_claim_widget")
            submit = st.form_submit_button("Create review request", type="primary", use_container_width=True)
        if submit:
            if not claim_id.strip():
                st.error("Claim ID is required.")
            else:
                key = f"ui-{uuid4().hex}"
                with st.spinner("Submitting for human review..."):
                    data, error = api_request(
                        "POST", f"/claims/{claim_id.strip()}/submit-for-review", headers={"Idempotency-Key": key}
                    )
                if error:
                    st.error(error)
                else:
                    st.success("Review request created or reused.")
                    st.session_state["last_review_data"] = data
                    st.session_state["active_review_id"] = data.get("review_id", "")
                    st.session_state["active_idempotency_key"] = key
        review_data = st.session_state.get("last_review_data")
        if review_data:
            st.metric("Review ID", review_data.get("review_id", "N/A"))
            badge(review_data.get("current_status"))
            st.write("Original recommendation:", review_data.get("original_recommendation", "N/A"))
            st.caption("Idempotency key: " + st.session_state.get("active_idempotency_key", ""))
    with tab2:
        st.warning("Demo mode: reviewer identity is not authenticated. Use only synthetic test records.")
        confirmed = st.checkbox(
            "I understand this records a persistent human-review decision for synthetic data.",
            key="review_confirmation_widget",
        )
        review_id = st.text_input(
            "Review ID", value=st.session_state.get("active_review_id", ""), key="decision_review_id_widget"
        )
        reviewer_id = st.text_input("Reviewer ID", value="REVIEWER-001", key="decision_reviewer_widget")
        decision = st.selectbox(
            "Decision", ["request_more_information", "override", "approve"], key="review_decision_widget"
        )
        reason = st.text_area("Reason", key="review_reason_widget")
        new_recommendation = None
        if decision == "override":
            new_recommendation = st.selectbox(
                "New recommendation",
                ["needs_review", "needs_information", "ready_for_human_review"],
                key="new_recommendation_widget",
            )
        send = st.button("Record decision", type="primary", disabled=not confirmed, use_container_width=True)
        if send:
            if not review_id.strip():
                st.error("Review ID is required.")
            elif not reviewer_id.strip():
                st.error("Reviewer ID is required.")
            elif decision in ("override", "request_more_information") and not reason.strip():
                st.error("A reason is required for this decision.")
            else:
                payload = {
                    "decision": decision,
                    "reviewer_id": reviewer_id.strip(),
                    "reason": reason.strip(),
                    "new_recommendation": new_recommendation if decision == "override" else None,
                }
                with st.spinner("Recording human-review decision..."):
                    data, error = api_request("POST", f"/reviews/{review_id.strip()}/decision", payload)
                if error:
                    st.error(error)
                else:
                    st.success("Human decision recorded successfully.")
                    st.json(data.get("decision", data))
                    st.info("Check the Audit Trail for the recorded decision.")

elif page == "Audit trail":
    header(
        "TRACEABILITY",
        "Case audit timeline",
        "Follow review requests and human decisions with timestamps, reasons and status transitions.",
    )
    with st.form("case_audit_form"):
        case_id = st.text_input("Case ID", value="CLM-1004", key="audit_case_widget")
        fetch = st.form_submit_button("Load audit history", type="primary", use_container_width=True)
    if fetch:
        if not case_id.strip():
            st.warning("Enter a case ID.")
        else:
            with st.spinner("Loading audit history..."):
                data, error = api_request("GET", f"/cases/{case_id.strip()}/audit")
            if error:
                st.error(error)
            else:
                st.session_state["audit_result_data"] = data
    audit_data = st.session_state.get("audit_result_data")
    if audit_data:
        st.metric("Recorded events", audit_data.get("total_events", 0))
        timeline = audit_data.get("timeline", [])
        if not timeline:
            st.info("No audit events found for this case.")
        for event in timeline:
            name = str(event.get("event", "event")).replace("_", " ").title()
            with st.expander(f"{name} · {event.get('timestamp', '')}"):
                st.json(event)
        st.download_button(
            "Download audit JSON",
            data=json.dumps(audit_data, indent=2),
            file_name=f"audit_{audit_data.get('case_id', 'case')}.json",
            mime="application/json",
            key="audit_download_button",
        )

html('<div class="kh-footer">KNOWLEDGEHUB · NORTHSTAR ASSURANCE · SYNTHETIC DATA PILOT · HUMAN REVIEW REQUIRED</div>')
