import uuid
import time
import logging
from typing import Any, Literal

from ..config import get_brand_config
from ..utils.supabase_client import get_supabase_service_client

logger = logging.getLogger(__name__)

GroundingStatus = Literal["fully_grounded", "partially_grounded", "insufficient_evidence"]


def _evaluate_grounding(question: str, chunks: list) -> GroundingStatus:
    """
    Evaluate whether retrieved chunks provide sufficient evidence to answer the question.
    
    Returns:
        - fully_grounded: Multiple relevant chunks with direct topical overlap
        - partially_grounded: Some chunks present but coverage is thin/tangential
        - insufficient_evidence: No chunks or irrelevant chunks
    """
    if not chunks:
        return "insufficient_evidence"
    
    # Simple heuristic: check for keyword overlap and chunk count
    # In production, this could use semantic similarity or an LLM judge
    question_lower = question.lower()
    question_keywords = set(
        word for word in question_lower.split()
        if len(word) > 3 and word not in {
            "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
            "explain", "describe", "tell", "show", "find", "calculate", "solve",
            "from", "with", "about", "this", "that", "these", "those", "there"
        }
    )
    
    if not question_keywords:
        # Question too generic or all stop words - can't judge
        return "partially_grounded" if len(chunks) >= 2 else "insufficient_evidence"
    
    # Count chunks with meaningful keyword overlap
    relevant_chunks = 0
    for chunk in chunks:
        content = chunk.get("content", "").lower()
        title = chunk.get("doc_title", "").lower()
        heading = chunk.get("section_heading", "").lower()
        
        combined_text = f"{content} {title} {heading}"
        chunk_keywords = set(word for word in combined_text.split() if len(word) > 3)
        
        overlap = question_keywords & chunk_keywords
        if len(overlap) >= 2:  # At least 2 meaningful keywords match
            relevant_chunks += 1
    
    # Decision thresholds
    if relevant_chunks >= 3 and len(chunks) >= 4:
        return "fully_grounded"
    elif relevant_chunks >= 1:
        return "partially_grounded"
    else:
        return "insufficient_evidence"


async def answer_doubt(
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    question: str,
    subject_id: uuid.UUID | None,
    chapter_id: uuid.UUID | None,
    language: str,
    parent_doubt_id: uuid.UUID | None,
) -> dict[str, Any]:
    start = time.time()
    client = get_supabase_service_client()

    # 1. Resolve subject name for filtering
    subject_name = None
    if subject_id:
        try:
            subj = client.table("subjects").select("name").eq("id", str(subject_id)).single().execute()
            if subj.data:
                subject_name = subj.data["name"]
        except Exception:
            pass

    # 2. PageIndex tree search — knowledge docs + user's lecture transcripts
    from .knowledge_service import search_knowledge
    chunks = await search_knowledge(
        query=question,
        subject=subject_name,
        user_id=str(user_id),
        limit=6,
    )
    logger.info(
        "RAG retrieval",
        extra={"chunks_retrieved": len(chunks), "question_len": len(question)},
    )

    # 2.5. Evaluate grounding status
    grounding_status = _evaluate_grounding(question, chunks)
    logger.info(
        "Grounding evaluation",
        extra={"grounding_status": grounding_status, "chunks": len(chunks)},
    )

    # 2.6. Resolve related concepts from chapter/subject
    related_concepts = []
    concept_id_for_logging = None
    if chapter_id:
        # If chapter is specified, get concepts from that chapter
        try:
            concepts_result = client.table("concepts").select(
                "id, name, description, difficulty_level"
            ).eq("chapter_id", str(chapter_id)).limit(3).execute()
            if concepts_result.data:
                related_concepts = [
                    {
                        "concept_id": c["id"],
                        "name": c["name"],
                        "description": c.get("description", ""),
                        "difficulty_level": c.get("difficulty_level", "Medium"),
                    }
                    for c in concepts_result.data
                ]
                # Use first concept for event logging
                concept_id_for_logging = concepts_result.data[0]["id"]
        except Exception as e:
            logger.warning("Failed to fetch concepts", extra={"error": str(e)})
    elif subject_id:
        # If only subject, get a few representative concepts
        try:
            concepts_result = client.table("concepts").select(
                "id, name, description, difficulty_level"
            ).eq("subject_id", str(subject_id)).limit(3).execute()
            if concepts_result.data:
                related_concepts = [
                    {
                        "concept_id": c["id"],
                        "name": c["name"],
                        "description": c.get("description", ""),
                        "difficulty_level": c.get("difficulty_level", "Medium"),
                    }
                    for c in concepts_result.data
                ]
                concept_id_for_logging = concepts_result.data[0]["id"]
        except Exception as e:
            logger.warning("Failed to fetch concepts", extra={"error": str(e)})

    # 3. Build RAG answer via Gemini
    answer, sources, follow_ups, tokens_used = await _call_llm(
        question, chunks, language, grounding_status
    )

    latency_ms = int((time.time() - start) * 1000)

    logger.info(
        "LLM call completed",
        extra={
            "model": "openrouter/google/gemma-3-4b-it:free",
            "tokens_used": tokens_used,
            "latency_ms": latency_ms,
            "endpoint": "tutor/ask",
            "user_id": str(user_id),
        },
    )

    # 4. Persist doubt_session
    doubt_row = client.table("doubt_sessions").insert({
        "user_id": str(user_id),
        "session_id": str(session_id),
        "question_text": question,
        "question_language": language,
        "subject_id": str(subject_id) if subject_id else None,
        "chapter_id": str(chapter_id) if chapter_id else None,
        "answer_text": answer,
        "answer_language": language,
        "sources": sources,
        "rag_chunks_used": len(chunks),
        "llm_model": "openrouter/google/gemma-3-4b-it:free",
        "tokens_used": tokens_used,
        "latency_ms": latency_ms,
        "parent_doubt_id": str(parent_doubt_id) if parent_doubt_id else None,
        "related_concept_ids": [c["concept_id"] for c in related_concepts] if related_concepts else [],
    }).execute()

    doubt_id = uuid.UUID(doubt_row.data[0]["id"])

    # 5. Log concept_interaction_event when concept is identified
    if concept_id_for_logging:
        try:
            client.table("concept_interaction_events").insert({
                "user_id": str(user_id),
                "session_id": str(session_id),
                "concept_id": str(concept_id_for_logging),
                "interaction_type": "tutor_question",
                "metadata": {
                    "doubt_id": str(doubt_id),
                    "question": question[:200],  # Truncate for storage
                    "grounding_status": grounding_status,
                },
            }).execute()
            logger.info("Concept interaction logged", extra={
                "concept_id": str(concept_id_for_logging),
                "doubt_id": str(doubt_id),
            })
        except Exception as e:
            logger.warning("Failed to log concept interaction", extra={"error": str(e)})

    return {
        "doubt_id": doubt_id,
        "answer": answer,
        "answer_language": language,
        "grounding_status": grounding_status,
        "sources": sources,
        "related_concepts": related_concepts,
        "follow_up_suggestions": follow_ups,
        "tokens_used": tokens_used,
        "latency_ms": latency_ms,
    }



async def _call_llm(
    question: str, chunks: list, language: str, grounding_status: GroundingStatus
) -> tuple[str, list, list[str], int]:
    """Call LLM via OpenRouter with RAG context. Enforces grounding requirement."""
    try:
        lang_instruction = {
            "hi": "Answer in Hindi.",
            "hinglish": "Answer in Hinglish (Hindi-English mix).",
            "en": "Answer in English.",
        }.get(language, "Answer in English.")

        brand = get_brand_config()
        
        # Modify system prompt based on grounding status
        if grounding_status == "insufficient_evidence":
            system = (
                f"You are {brand.public_product_name}, an expert tutor for JEE/NEET/UPSC students. {lang_instruction} "
                "IMPORTANT: You have been provided with reference material, but it does NOT contain sufficient information "
                "to answer this question. You MUST inform the student that you don't have grounded sources for this topic, "
                "and ask them to either rephrase the question or specify which syllabus topic they're asking about. "
                "Do NOT attempt to answer from general knowledge while claiming to be source-based."
            )
        else:
            system = (
                f"You are {brand.public_product_name}, an expert tutor for JEE/NEET/UPSC students. {lang_instruction} "
                "Be concise, accurate, and always cite your sources using [SOURCE N] markers. "
                "Only use information from the provided sources - do not add facts from general knowledge."
            )

        if chunks and grounding_status != "insufficient_evidence":
            context_blocks = []
            for i, c in enumerate(chunks, 1):
                title = c.get("doc_title", "Reference")
                doc_type = c.get("document_type", "")
                heading = c.get("section_heading", "")
                page_range = c.get("page_range", "")
                source_type = c.get("source_type", "document")

                if source_type == "lecture":
                    meta = f"[Lecture] {title}"
                    if heading and heading.lower() != "summary":
                        meta += f" › {heading}"
                else:
                    meta = f"{title}"
                    if doc_type:
                        meta += f" ({doc_type})"
                    if heading:
                        meta += f" › {heading}"
                    if page_range:
                        meta += f" pp.{page_range}"
                context_blocks.append(f"[SOURCE {i}: {meta}]\n{c.get('content', '')}")
            context_str = "\n\n---\n\n".join(context_blocks)
            
            if grounding_status == "partially_grounded":
                user_message = (
                    f"Use the following reference material to answer the question. "
                    f"Cite each source you use with its [SOURCE N] tag. "
                    f"NOTE: The available sources provide partial information but may not fully cover the question. "
                    f"Answer what you can from the sources, clearly indicate what's covered, and note any gaps.\n\n"
                    f"{context_str}\n\n"
                    f"---\n\nQuestion: {question}\n\n"
                    f"Answer (cite sources, note any gaps in coverage, then suggest 2-3 follow-up questions):"
                )
            else:  # fully_grounded
                user_message = (
                    f"Use the following reference material to answer the question. "
                    f"Cite each source you use with its [SOURCE N] tag.\n\n"
                    f"{context_str}\n\n"
                    f"---\n\nQuestion: {question}\n\n"
                    f"Answer (cite sources, then suggest 2-3 follow-up questions at the end):"
                )
        else:
            # insufficient_evidence case
            user_message = (
                f"Question: {question}\n\n"
                f"The reference material provided does not contain sufficient information to answer this question. "
                f"Politely inform the student that you don't have grounded sources for this topic. "
                f"Ask them to either:\n"
                f"1. Rephrase the question with more specific syllabus context, or\n"
                f"2. Name the specific chapter/topic they're studying.\n\n"
                f"Do NOT attempt to answer from general knowledge."
            )

        logger.info(
            "Calling LLM",
            extra={"chunks": len(chunks), "language": language, "q_len": len(question)},
        )

        from ..utils.llm import get_llm
        from langchain_core.messages import SystemMessage, HumanMessage
        llm = get_llm(temperature=0.3, max_tokens=1024)
        response = await llm.ainvoke([
            SystemMessage(content=system),
            HumanMessage(content=user_message),
        ])

        answer = response.content or ""
        tokens = response.response_metadata.get("token_usage", {}).get("total_tokens", 0) if response.response_metadata else 0
        sources = [
            {
                "title":       c.get("doc_title", "Reference"),
                "chapter":     c.get("section_heading") or c.get("subject") or "",
                "page":        c.get("page_number"),
                "page_range":  c.get("page_range"),
                "source_type": c.get("source_type", "document"),
                "youtube_video_id": c.get("youtube_video_id"),
                "excerpt":     c.get("content", "")[:200],
            }
            for c in chunks
        ]
        follow_ups = _extract_follow_ups(answer)
        return answer, sources, follow_ups, tokens

    except Exception as e:
        logger.error("LLM call failed — returning fallback: %s", e, exc_info=True)
        return (
            "I'm unable to answer right now. Please try again in a moment.",
            [],
            [],
            0,
        )


def _extract_follow_ups(answer: str) -> list[str]:
    lines = answer.split("\n")
    suggestions = [l.strip("- •1234567890. ") for l in lines if "?" in l and len(l.strip()) > 10]
    return suggestions[:3]
