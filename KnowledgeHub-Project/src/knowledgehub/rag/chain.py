import os
import json

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.output_parsers import StrOutputParser

from knowledgehub.retrieval.dense import dense_search
from knowledgehub.retrieval.hybrid import hybrid_search
from knowledgehub.rag.prompts import rag_prompt
from knowledgehub.rag.contextualizer import contextualize_question

from knowledgehub.memory.conversation import save_message
from knowledgehub.services.fallback import generation_fallback
from knowledgehub.services.reliability import retry_transient, TransientError

def ask_knowledgehub(
    question: str,
    source_types=None,
    top_k: int = 5,
    retrieval_mode: str = "hybrid",
    session_id: str | None = None,
    role: str = "claims_officer",
    effective_date: str | None = None
):
    standalone_question = contextualize_question(
    question,
    session_id
)
    if not question.strip():
        raise ValueError("Question cannot be empty")

    normalized_q = question.strip().lower().rstrip("!?.,")
    greetings = {"hi", "hii", "hiii", "hello", "hey", "heyy", "good morning", "good afternoon", "good evening"}
    capability_phrases = ("what can you do", "what can u do", "every functionality", "your functionality", "your capabilities", "how can you help", "help me")
    if normalized_q in greetings or any(p in normalized_q for p in capability_phrases):
        return {
            "answer": (
                "Hello! I am the **KnowledgeHub V2 Assistant** for Northstar Assurance. Here is what I can help you with:\n\n"
                "- **Policy & Coverage Questions:** Explain motor policy wordings, exclusions, deductibles, and coverage rules with document citations.\n"
                "- **SOPs & Claims Guidance:** Answer questions about claim registration, surveyor assignment, repair estimate validation, and escalation.\n"
                "- **Synthetic Claim Details:** Look up details on synthetic claims (e.g., `CLM-1001`, `CLM-1004`) and rate cards.\n\n"
                "Try asking: *\"Give details about CLM-1001\"* or *\"When is fire damage covered?\"*"
            ),
            "citations": [],
            "retrieved_chunks": [],
            "abstained": False,
        }

    if not 1 <= top_k <= 8:
        raise ValueError("top_k must be between 1 and 8")

    if retrieval_mode == "dense":

     documents = dense_search(
        standalone_question,
        top_k=8,
        source_types=source_types,
        role=role,
        effective_date=effective_date
    )[:top_k]
    elif retrieval_mode == "hybrid":

        retrieval = hybrid_search(
        standalone_question,
        source_types=source_types,
        top_k=min(top_k, 5),
        role=role,
        effective_date=effective_date
    )

        documents = retrieval["reranked"]

    else:
     raise ValueError("Invalid retrieval mode")



    abstention = {
        "answer": "Insufficient evidence in the provided documents.",
        "citations": [],
        "retrieved_chunks": documents,
        "abstained": True
    }

    if not documents:
        return abstention

    context = "\n\n".join(
        f"Chunk ID: {doc['chunk_id']}\n"
        f"Document ID: {doc['metadata'].get('document_id')}\n"
        f"Source Type: {doc['metadata'].get('source_type')}\n"
        f"Page: {doc['metadata'].get('page', 'N/A')}\n"
        f"Section: {doc['metadata'].get('section', 'N/A')}\n"
        f"Content: {doc['content']}"
        for doc in documents
    )

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        temperature=0,
        google_api_key=os.environ["GOOGLE_API_KEY"]
    )

    chain = rag_prompt | llm | StrOutputParser()

    @retry_transient(max_retries=2)
    def generate_answer():
       try:
        return chain.invoke({
            "context": context,
            "question": question
        })
       except (
        TimeoutError,
        ConnectionError
    ) as error:
        raise TransientError(str(error)) from error


    try:
     response = generate_answer()

    except TransientError:
     return finish(generation_fallback(documents))
    print("\nRAW GEMINI RESPONSE:")
    print(repr(response))

    try:
     start = response.index("{")
     end = response.rindex("}") + 1

     cleaned_response = response[start:end]

     data = json.loads(cleaned_response)

    except (ValueError, json.JSONDecodeError, TypeError):
     return finish(abstention)

    if not isinstance(data, dict):
        return abstention

    if data.get("abstained", True) is not False:
        return abstention

    answer = data.get("answer")
    citation_ids = data.get("citation_ids")

    if (
        not isinstance(answer, str)
        or not answer.strip()
        or not isinstance(citation_ids, list)
        or not citation_ids
    ):
        return abstention

    valid_chunks = {
        doc["chunk_id"]: doc
        for doc in documents
    }

    # Reject responses containing unknown citation IDs.
    if any(
        not isinstance(chunk_id, str)
        or chunk_id not in valid_chunks
        for chunk_id in citation_ids
    ):
        return abstention

    citations = []

    for chunk_id in dict.fromkeys(citation_ids):

        metadata = valid_chunks[chunk_id]["metadata"]

        citations.append({
            "chunk_id": chunk_id,
            "document_id": metadata.get("document_id"),
            "source_type": metadata.get("source_type"),
            "page": metadata.get("page"),
            "section": metadata.get("section")
        })

    return {
        "answer": answer,
        "citations": citations,
        "retrieved_chunks": documents,
        "abstained": False
    }
