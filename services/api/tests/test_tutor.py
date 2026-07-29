import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from .conftest import TEST_USER_ID, TEST_DOUBT_ID, TEST_SESSION_ID, make_sb_mock


@pytest.mark.asyncio
async def test_ask_success(client):
    sb, chain, exe = make_sb_mock()
    # Router creates a study_session when no session_id provided, then calls answer_doubt
    chain.execute.return_value = MagicMock(data=[{"id": str(TEST_SESSION_ID)}])

    mock_answer = {
        "doubt_id": TEST_DOUBT_ID,
        "answer": "Newton's first law states...",
        "answer_language": "en",
        "sources": [],
        "related_concepts": [],
        "follow_up_suggestions": [],
        "tokens_used": 250,
        "latency_ms": 800,
    }

    with patch("services.api.routers.tutor.get_supabase_service_client", return_value=sb), \
         patch("services.api.routers.tutor.answer_doubt", new_callable=AsyncMock, return_value=mock_answer):
        r = await client.post("/api/v1/tutor/ask", json={"question": "What is Newton's first law?"})

    assert r.status_code == 200
    body = r.json()
    assert "answer" in body
    assert "sources" in body
    assert body["tokens_used"] == 250


@pytest.mark.asyncio
async def test_ask_question_too_short(client):
    r = await client.post("/api/v1/tutor/ask", json={"question": "hi"})
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_ask_no_session_id(client):
    """Router auto-creates a study_session when none is provided."""
    sb, chain, exe = make_sb_mock()
    chain.execute.return_value = MagicMock(data=[{"id": str(TEST_SESSION_ID)}])

    mock_answer = {
        "doubt_id": TEST_DOUBT_ID,
        "answer": "Photosynthesis converts light to sugar.",
        "answer_language": "en",
        "sources": [], "related_concepts": [], "follow_up_suggestions": [],
        "tokens_used": 80, "latency_ms": 400,
    }

    with patch("services.api.routers.tutor.get_supabase_service_client", return_value=sb), \
         patch("services.api.routers.tutor.answer_doubt", new_callable=AsyncMock, return_value=mock_answer):
        r = await client.post("/api/v1/tutor/ask", json={"question": "What is photosynthesis?"})

    assert r.status_code == 200


@pytest.mark.asyncio
async def test_get_history(client):
    sb, chain, exe = make_sb_mock()
    chain.execute.return_value = MagicMock(data=[{"id": str(TEST_DOUBT_ID), "question_text": "Q?"}], count=1)

    with patch("services.api.routers.tutor.get_supabase_service_client", return_value=sb):
        r = await client.get("/api/v1/tutor/history")

    assert r.status_code == 200
    body = r.json()
    assert "doubts" in body
    assert body["total"] == 1


@pytest.mark.asyncio
async def test_get_doubt_found(client):
    sb, chain, exe = make_sb_mock()
    chain.execute.return_value = MagicMock(data={"id": str(TEST_DOUBT_ID), "answer_text": "Answer"})

    with patch("services.api.routers.tutor.get_supabase_service_client", return_value=sb):
        r = await client.get(f"/api/v1/tutor/doubt/{TEST_DOUBT_ID}")

    assert r.status_code == 200
    assert "doubt" in r.json()


@pytest.mark.asyncio
async def test_get_doubt_not_found(client):
    sb, chain, exe = make_sb_mock()
    chain.execute.return_value = MagicMock(data=None)

    with patch("services.api.routers.tutor.get_supabase_service_client", return_value=sb):
        r = await client.get(f"/api/v1/tutor/doubt/{TEST_DOUBT_ID}")

    assert r.status_code == 404
    assert r.json()["detail"]["code"] == "DOUBT_NOT_FOUND"


@pytest.mark.asyncio
async def test_feedback(client):
    sb, chain, exe = make_sb_mock()
    chain.execute.return_value = MagicMock(data=[{}])

    with patch("services.api.routers.tutor.get_supabase_service_client", return_value=sb):
        r = await client.post(f"/api/v1/tutor/doubt/{TEST_DOUBT_ID}/feedback", json={"was_helpful": True})

    assert r.status_code == 200
    assert r.json()["success"] is True


@pytest.mark.asyncio
async def test_ask_with_session_id(client):
    sb, chain, exe = make_sb_mock()
    chain.execute.side_effect = [
        MagicMock(data={"subscription_tier": "pro"}),
        MagicMock(data=None, count=0),
    ]
    mock_answer = {
        "doubt_id": TEST_DOUBT_ID, "answer": "...", "answer_language": "en",
        "sources": [], "related_concepts": [], "follow_up_suggestions": [],
        "tokens_used": 100, "latency_ms": 500,
    }
    with patch("services.api.routers.tutor.get_supabase_service_client", return_value=sb), \
         patch("services.api.routers.tutor.answer_doubt", new_callable=AsyncMock, return_value=mock_answer):
        r = await client.post("/api/v1/tutor/ask", json={
            "question": "Explain Boyle's law in detail",
            "session_id": str(TEST_SESSION_ID),
        })
    assert r.status_code == 200



# ─────────────────────────────────────────────────────────────────────────────
# Phase 1: Grounding sufficiency tests
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_tutor_fully_grounded_response():
    """Test that a question with good source coverage returns fully_grounded status."""
    from services.api.services.tutor_service import _evaluate_grounding
    
    question = "Explain Newton's second law of motion and its applications"
    chunks = [
        {
            "doc_title": "Physics Class 11",
            "section_heading": "Laws of Motion",
            "content": "Newton's second law states that force equals mass times acceleration. F = ma. "
                      "This fundamental principle explains how forces affect motion in various scenarios.",
            "page_number": 42,
        },
        {
            "doc_title": "Mechanics Fundamentals",
            "section_heading": "Applications of Newton's Laws",
            "content": "The second law applies to many real-world situations including vehicle acceleration, "
                      "rocket propulsion, and analyzing forces in mechanical systems.",
            "page_number": 18,
        },
        {
            "doc_title": "JEE Physics",
            "content": "Newton's laws form the foundation of classical mechanics. The second law provides "
                      "quantitative relationship between force, mass, and acceleration.",
            "page_number": 67,
        },
        {
            "doc_title": "Motion and Force",
            "section_heading": "Newton's Laws",
            "content": "Understanding how acceleration depends on both force and mass is crucial. "
                      "Applications include calculating stopping distances, analyzing collisions.",
            "page_number": 102,
        },
    ]
    
    status = _evaluate_grounding(question, chunks)
    assert status == "fully_grounded"


@pytest.mark.asyncio
async def test_tutor_insufficient_evidence():
    """Test that a question with no matching sources returns insufficient_evidence."""
    from services.api.services.tutor_service import _evaluate_grounding
    
    question = "Explain quantum entanglement and Bell's theorem"
    chunks = [
        {
            "doc_title": "Thermodynamics Basics",
            "content": "The first law of thermodynamics states energy cannot be created or destroyed.",
            "page_number": 5,
        },
        {
            "doc_title": "Chemical Bonding",
            "content": "Ionic bonds form between metals and non-metals through electron transfer.",
            "page_number": 23,
        },
    ]
    
    status = _evaluate_grounding(question, chunks)
    assert status == "insufficient_evidence"


@pytest.mark.asyncio
async def test_tutor_insufficient_evidence_empty_chunks():
    """Test that no chunks returns insufficient_evidence."""
    from services.api.services.tutor_service import _evaluate_grounding
    
    question = "What is the capital of France?"
    chunks = []
    
    status = _evaluate_grounding(question, chunks)
    assert status == "insufficient_evidence"


@pytest.mark.asyncio
async def test_tutor_partially_grounded():
    """Test that tangential retrieval returns partially_grounded."""
    from services.api.services.tutor_service import _evaluate_grounding
    
    question = "Derive the formula for escape velocity from Earth's surface"
    chunks = [
        {
            "doc_title": "Gravitation",
            "section_heading": "Gravitational Potential Energy",
            "content": "The gravitational potential energy depends on mass, height, and gravitational field strength.",
            "page_number": 78,
        },
        {
            "doc_title": "Kinematics",
            "content": "Velocity is the rate of change of displacement. It has both magnitude and direction.",
            "page_number": 12,
        },
    ]
    
    status = _evaluate_grounding(question, chunks)
    assert status == "partially_grounded"


@pytest.mark.asyncio
async def test_tutor_answer_with_insufficient_evidence_no_fabrication():
    """Test that insufficient_evidence case doesn't fabricate citations."""
    sb, chain, exe = make_sb_mock()
    chain.execute.return_value = MagicMock(data=[{"id": str(TEST_SESSION_ID)}])
    
    mock_answer = {
        "doubt_id": TEST_DOUBT_ID,
        "answer": "I don't have grounded sources for this specific topic in my knowledge base. "
                 "Could you rephrase with more syllabus context or specify the chapter you're studying?",
        "answer_language": "en",
        "grounding_status": "insufficient_evidence",
        "sources": [],  # No sources should be returned
        "related_concepts": [],
        "follow_up_suggestions": [],
        "tokens_used": 50,
        "latency_ms": 300,
    }
    
    with patch("services.api.routers.tutor.get_supabase_service_client", return_value=sb), \
         patch("services.api.routers.tutor.answer_doubt", new_callable=AsyncMock, return_value=mock_answer):
        r = await client.post("/api/v1/tutor/ask", json={"question": "What is dark matter?"})
    
    assert r.status_code == 200
    body = r.json()
    assert body["grounding_status"] == "insufficient_evidence"
    assert len(body["sources"]) == 0  # No fabricated sources
    assert "don't have grounded sources" in body["answer"].lower() or "not have" in body["answer"].lower()
