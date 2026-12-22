#Connects question processing, document retrieval, Gemini,
#conversation memory and response generation

import os
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.output_parsers import StrOutputParser
from knowledgehub.retrieval.hybrid import hybrid_search
from knowledgehub.rag.prompts import rag_prompt
from knowledgehub.rag.contextualizer import contextualize_question
from knowledgehub.memory.conversation import save_message
from knowledgehub.services.fallback import generation_fallback
from knowledgehub.services.reliability import retry_transient, TransientError


def ask_knowledgehub(
    question: str,
    source_types=None,
    top_k: int = 8,
    retrieval_mode: str = "hybrid",
    session_id: str | None = None,
    role: str = "claims_officer",
    effective_date: str | None = None,
):
    if not question or not question.strip():
        raise ValueError("Question cannot be empty")

    normalized_q = question.strip().lower().rstrip("!?.,")
    greetings = {"hi", "hii", "hiii", "hello", "hey", "heyy", "good morning", "good afternoon", "good evening"}
    capability_phrases = (
        "what can you do",
        "what can u do",
        "every functionality",
        "your functionality",
        "your capabilities",
        "how can you help",
        "help me",
    )
    if normalized_q in greetings or any(p in normalized_q for p in capability_phrases):
        return {
            "answer": (
                "Hello! I am the **KnowledgeHub V2 Assistant** for Northstar Assurance. Here is what I can help you with:\n\n"
                "- **Policy & Coverage Questions:** Explain motor policy wordings, exclusions, deductibles, and coverage rules with citations.\n"
                "- **SOPs & Claims Guidance:** Answer questions about claim registration, surveyor assignment, repair estimate validation, and escalation.\n"
                "- **Synthetic Claim Details:** Look up details on synthetic claims (e.g., `CLM-1001`, `CLM-1004`) and rate cards.\n\n"
                "Try asking: *\"Give details about CLM-1001\"* or *\"What is covered under motor policy?\"*"
            ),
            "citations": [],
            "retrieved_chunks": [],
            "abstained": False,
        }

    standalone_question = contextualize_question(question, session_id)

    retrieval = hybrid_search(
        query=standalone_question,
        source_types=source_types,
        top_k=top_k,
        role=role,
        effective_date=effective_date,
    )
    documents = retrieval.get("reranked") or retrieval.get("fused") or []

    context = "\n\n".join(
        f"[{doc.get('chunk_id')}] (Doc: {doc.get('metadata', {}).get('document_id')}, "
        f"Type: {doc.get('metadata', {}).get('source_type')}, "
        f"Page: {doc.get('metadata', {}).get('page', 'N/A')})\n{doc.get('content', '')}"
        for doc in documents
    ) or "No matching documents retrieved."

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        temperature=0,
        google_api_key=os.environ["GOOGLE_API_KEY"],
    )
    chain = rag_prompt | llm | StrOutputParser()

    @retry_transient(max_retries=2)
    def generate_answer():
        try:
            return chain.invoke({"context": context, "question": standalone_question})
        except (TimeoutError, ConnectionError) as error:
            raise TransientError(str(error)) from error

    try:
        answer = generate_answer().strip()
    except TransientError:
        return generation_fallback(documents)

    citations = [
        {
            "chunk_id": doc.get("chunk_id"),
            "document_id": doc.get("metadata", {}).get("document_id", "Unknown"),
            "source_type": doc.get("metadata", {}).get("source_type", "N/A"),
            "page": doc.get("metadata", {}).get("page", "N/A"),
            "content": doc.get("content", ""),
        }
        for doc in documents[:5]
    ]

    if session_id:
        save_message(session_id, "user", question)
        save_message(session_id, "assistant", answer)

    return {
        "answer": answer,
        "citations": citations,
        "retrieved_chunks": documents,
        "abstained": False,
    }
