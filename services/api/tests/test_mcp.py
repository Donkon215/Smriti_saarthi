"""
Tests for MCP tools in routers/mcp.py.

Strategy: mock _auth_partner, _resolve_student, _ensure_mapping and the
underlying service calls so tests stay fast and deterministic.
The MCP tools are plain async functions — call them directly (no HTTP layer needed).
"""
import uuid
import inspect
import pytest
from datetime import date
from unittest.mock import AsyncMock, patch, MagicMock

PARTNER_ID  = str(uuid.uuid4())
KEY_ID      = str(uuid.uuid4())
STUDENT_ID  = "pw_student_001"
USER_ID     = uuid.uuid4()

PARTNER_CTX = {
    "partner_id": PARTNER_ID,
    "key_id": KEY_ID,
    "allowed_features": ["tutor", "retention", "planner", "mcq", "content"],
}


def test_public_tool_signatures_do_not_expose_api_keys():
    from services.api.routers import mcp as mcp_router

    tools = [
        mcp_router.solve_doubt,
        mcp_router.get_revision_deck,
        mcp_router.submit_revision_result,
        mcp_router.get_study_plan,
        mcp_router.run_mcq_test,
        mcp_router.submit_mcq_answers,
        mcp_router.process_video,
        mcp_router.get_video_status,
    ]

    assert all("_api_key" not in inspect.signature(tool).parameters for tool in tools)


def test_embed_token_cannot_switch_student_scope():
    from services.api.routers.mcp import _require_student_scope

    partner = {
        "token_type": "embed",
        "student_id": STUDENT_ID,
    }

    _require_student_scope(partner, STUDENT_ID)
    with pytest.raises(PermissionError, match="does not permit this student"):
        _require_student_scope(partner, "different-student")


def test_ensure_mapping_provisions_partner_student():
    from services.api.routers.mcp import _ensure_mapping

    client = MagicMock()
    chain = MagicMock()
    client.table.return_value = chain
    for method in ("select", "eq", "maybe_single", "upsert"):
        getattr(chain, method).return_value = chain
    chain.execute.side_effect = [
        MagicMock(data={"vidyai_user_id": None}),
        MagicMock(data=[{}]),
    ]
    client.auth.admin.create_user.return_value = MagicMock(
        user=MagicMock(id=str(USER_ID))
    )

    with patch(
        "services.api.routers.mcp.get_supabase_service_client",
        return_value=client,
    ):
        mapped_user = _ensure_mapping(PARTNER_ID, STUDENT_ID, "JEE")

    assert mapped_user == USER_ID
    assert chain.upsert.call_args.kwargs == {
        "on_conflict": "partner_id,external_student_id"
    }


@pytest.mark.asyncio
async def test_mcp_endpoint_uses_authorization_header():
    from fastapi.responses import JSONResponse
    from starlette.requests import Request
    from services.api.routers import mcp as mcp_router

    request = Request({
        "type": "http",
        "method": "POST",
        "path": "/mcp/",
        "headers": [(b"authorization", b"Bearer vida_live_header_key")],
        "query_string": b"",
        "server": ("test", 80),
        "client": ("test", 123),
        "scheme": "http",
    })
    middleware = mcp_router.MCPPartnerAuthMiddleware(
        lambda scope, receive, send: None
    )
    call_next = AsyncMock(return_value=JSONResponse({"ok": True}))

    with patch(
        "services.api.routers.mcp.validate_partner_token",
        return_value=PARTNER_CTX,
    ) as validate:
        response = await middleware.dispatch(request, call_next)

    assert response.status_code == 200
    validate.assert_called_once_with("vida_live_header_key")


@pytest.mark.asyncio
async def test_mcp_asgi_transport_initializes(app):
    from httpx import ASGITransport, AsyncClient

    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "pytest", "version": "1.0"},
        },
    }

    with patch(
        "services.api.routers.mcp.validate_partner_token",
        return_value=PARTNER_CTX,
    ), patch(
        "services.api.middleware.get_allowed_origins",
        return_value=set(),
    ):
        async with app.router.lifespan_context(app):
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as client:
                response = await client.post(
                    "/mcp/",
                    headers={
                        "Authorization": "Bearer vida_live_transport_test",
                        "Accept": "application/json, text/event-stream",
                    },
                    json=payload,
                )

    assert response.status_code == 200
    from api.config import get_brand_config
    brand = get_brand_config()
    assert response.json()["result"]["serverInfo"]["name"] == f"{brand.public_product_name} MCP"

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _sb_mock():
    from tests.conftest import make_sb_mock
    return make_sb_mock()


def _patch_auth(partner_ctx=None):
    return patch(
        "services.api.routers.mcp._auth_partner",
        return_value=partner_ctx or PARTNER_CTX,
    )


def _patch_resolve(user_id=None):
    return patch(
        "services.api.routers.mcp._resolve_student",
        return_value=user_id or USER_ID,
    )


def _patch_ensure():
    return patch("services.api.routers.mcp._ensure_mapping")


def _patch_record():
    return patch("services.api.routers.mcp.record_usage")


# ─────────────────────────────────────────────────────────────────────────────
# solve_doubt
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_solve_doubt_returns_answer():
    from services.api.routers.mcp import solve_doubt

    fake_result = {
        "answer": "F = ma is Newton's second law.",
        "sources": [{"content_chunk": "Newton's Laws..."}],
        "related_concepts": ["force", "acceleration"],
        "answer_language": "en",
        "tokens_used": 120,
    }

    sb, chain, _ = _sb_mock()
    # subject lookup returns a dict (maybe_single), session insert returns list
    call_n = 0
    def exe():
        nonlocal call_n
        call_n += 1
        if call_n == 1:   # subjects lookup — return dict with "id"
            return MagicMock(data={"id": str(uuid.uuid4())})
        return MagicMock(data=[{"id": str(uuid.uuid4())}])
    chain.execute.side_effect = lambda: exe()

    with _patch_auth(), _patch_resolve(), _patch_ensure(), _patch_record(), \
         patch("services.api.routers.mcp.get_supabase_service_client", return_value=sb), \
         patch("services.api.routers.mcp.answer_doubt", new=AsyncMock(return_value=fake_result)):

        result = await solve_doubt(
            question="Explain Newton's second law",
            student_id=STUDENT_ID,
            subject="Physics",
            language="en",
        )

    assert result["answer"] == fake_result["answer"]
    assert result["tokens_used"] == 120
    assert isinstance(result["sources"], list)


@pytest.mark.asyncio
async def test_solve_doubt_auth_failure_raises():
    from services.api.routers.mcp import solve_doubt

    with patch("services.api.routers.mcp._auth_partner", side_effect=PermissionError("bad key")):
        with pytest.raises(PermissionError):
            await solve_doubt(question="q", student_id="s")


# ─────────────────────────────────────────────────────────────────────────────
# get_revision_deck
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_revision_deck_returns_cards():
    from services.api.routers.mcp import get_revision_deck

    fake_deck = {
        "cards": [
            {
                "concept_id": str(uuid.uuid4()),
                "mastery_score": 0.4,
                "scheduled_date": date.today().isoformat(),
                "concepts": {"name": "Kinematics", "subject_id": "phy", "chapter_id": "ch1", "difficulty_level": "Medium"},
            }
        ],
        "total_due": 1,
        "estimated_minutes": 5,
        "new_cards": 0,
        "streak": 3,
    }

    with _patch_auth(), _patch_resolve(), _patch_ensure(), _patch_record(), \
         patch("services.api.routers.mcp.get_todays_deck", new=AsyncMock(return_value=fake_deck)):

        result = await get_revision_deck(student_id=STUDENT_ID, exam_type="JEE")

    assert result["total_due"] == 1
    assert len(result["cards"]) == 1
    assert result["cards"][0]["concept_name"] == "Kinematics"


@pytest.mark.asyncio
async def test_get_revision_deck_new_student_empty():
    """Student not yet mapped → empty deck, no error."""
    from services.api.routers.mcp import get_revision_deck

    with _patch_auth(), _patch_ensure(), _patch_record(), \
         patch("services.api.routers.mcp._resolve_student", return_value=None):

        result = await get_revision_deck(student_id="brand_new", exam_type="NEET")

    assert result["cards"] == []
    assert result["total_due"] == 0


# ─────────────────────────────────────────────────────────────────────────────
# submit_revision_result
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_submit_revision_result():
    from services.api.routers.mcp import submit_revision_result

    concept_id = str(uuid.uuid4())
    review_result = {
        "next_review_date": date.today(),
        "new_interval_days": 3,
        "new_mastery_state": "reviewing",
    }

    sb, chain, _ = _sb_mock()
    chain.execute.return_value = MagicMock(data=[{"id": str(uuid.uuid4())}])

    with _patch_auth(), _patch_resolve(), _patch_record(), \
         patch("services.api.routers.mcp.get_supabase_service_client", return_value=sb), \
         patch("services.api.routers.mcp.compute_fsrs_update", new=AsyncMock(return_value=review_result)):

        result = await submit_revision_result(
            student_id=STUDENT_ID,
            concept_id=concept_id,
            quality_score=4,
            response_time_ms=1500,
        )

    assert result["mastery_state"] == "reviewing"
    assert result["new_interval_days"] == 3
    assert "next_review_date" in result


@pytest.mark.asyncio
async def test_submit_revision_result_unknown_student_raises():
    from services.api.routers.mcp import submit_revision_result

    with _patch_auth(), _patch_record(), \
         patch("services.api.routers.mcp._resolve_student", return_value=None):

        with pytest.raises(ValueError, match="not found"):
            await submit_revision_result(
                student_id="ghost", concept_id=str(uuid.uuid4()),
                quality_score=3, response_time_ms=500,
            )


# ─────────────────────────────────────────────────────────────────────────────
# get_study_plan
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_study_plan_existing_plan():
    from services.api.routers.mcp import get_study_plan

    existing_plan = {
        "plan_date": date.today().isoformat(),
        "slots": [{"subject": "Physics", "hours": 2}],
        "total_hours": 6,
        "completion_percent": 33,
    }

    sb, chain, _ = _sb_mock()
    # First call = fetch existing plan → returns data
    chain.execute.return_value = MagicMock(data=existing_plan)

    with _patch_auth(), _patch_resolve(), _patch_ensure(), _patch_record(), \
         patch("services.api.routers.mcp.get_supabase_service_client", return_value=sb):

        result = await get_study_plan(
            student_id=STUDENT_ID,
            exam_type="JEE",
            exam_date=(date.today().replace(year=date.today().year + 1)).isoformat(),
        )

    assert result["plan_date"] == date.today().isoformat()
    assert isinstance(result["slots"], list)


@pytest.mark.asyncio
async def test_get_study_plan_generates_for_new_student():
    from services.api.routers.mcp import get_study_plan

    generated = {
        "today": {
            "slots": [{"subject": "Maths", "hours": 3}],
            "total_hours": 6,
            "completion_percent": 0,
        }
    }

    sb, chain, _ = _sb_mock()
    chain.execute.return_value = MagicMock(data=None)  # no existing plan

    with _patch_auth(), _patch_resolve(), _patch_ensure(), _patch_record(), \
         patch("services.api.routers.mcp.get_supabase_service_client", return_value=sb), \
         patch("services.api.routers.mcp.generate_study_plan", new=AsyncMock(return_value=generated)):

        result = await get_study_plan(
            student_id=STUDENT_ID,
            exam_type="JEE",
            exam_date=(date.today().replace(year=date.today().year + 1)).isoformat(),
        )

    assert isinstance(result["slots"], list)


@pytest.mark.asyncio
async def test_get_study_plan_new_student_empty():
    """Unmapped student → empty plan, no exception."""
    from services.api.routers.mcp import get_study_plan

    with _patch_auth(), _patch_ensure(), _patch_record(), \
         patch("services.api.routers.mcp._resolve_student", return_value=None):

        result = await get_study_plan(
            student_id="new_stu", exam_type="NEET",
            exam_date=(date.today().replace(year=date.today().year + 1)).isoformat(),
        )

    assert result["slots"] == []
    assert result["total_hours"] == 0


# ─────────────────────────────────────────────────────────────────────────────
# run_mcq_test
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_run_mcq_test_returns_questions():
    from services.api.routers.mcp import run_mcq_test

    fake_qs = [
        {
            "id": str(uuid.uuid4()),
            "question_text": "What is F=ma?",
            "options": {"A": "Force", "B": "Mass", "C": "Acceleration", "D": "Velocity"},
            "subject_id": None,
            "chapter_id": None,
            "difficulty_level": "Medium",
            "year": 2022,
            "source": "JEE",
            "exam_type": "JEE",
        }
    ]

    test_sess_id = str(uuid.uuid4())
    sb, chain, _ = _sb_mock()
    # No subject filter → calls are: study_sessions insert, test_sessions insert
    chain.execute.return_value = MagicMock(data=[{"id": test_sess_id}])

    with _patch_auth(), _patch_resolve(), _patch_ensure(), _patch_record(), \
         patch("services.api.routers.mcp.get_supabase_service_client", return_value=sb), \
         patch("services.api.routers.mcp.fetch_questions", new=AsyncMock(return_value=fake_qs)):

        result = await run_mcq_test(
            student_id=STUDENT_ID,
            exam_type="JEE",
            count=1,
        )

    assert "session_id" in result
    assert len(result["questions"]) == 1
    assert result["questions"][0]["question_text"] == "What is F=ma?"
    # correct_option must be stripped from returned questions
    assert "correct_option" not in result["questions"][0]


# ─────────────────────────────────────────────────────────────────────────────
# _auth_partner unit tests (isolated)
# ─────────────────────────────────────────────────────────────────────────────

def test_auth_partner_invalid_key_raises():
    from services.api.routers.mcp import _auth_partner

    sb, chain, _ = _sb_mock()
    chain.execute.return_value = MagicMock(data=None)  # key not found

    with patch("services.api.dependencies_partner.get_supabase_service_client", return_value=sb):
        with pytest.raises(PermissionError, match="invalid_token"):
            _auth_partner("vida_live_nonexistent_key")


def test_auth_partner_inactive_key_raises():
    from services.api.routers.mcp import _auth_partner

    sb, chain, _ = _sb_mock()
    chain.execute.return_value = MagicMock(data={"id": KEY_ID, "partner_id": PARTNER_ID, "is_active": False, "expires_at": None})

    with patch("services.api.dependencies_partner.get_supabase_service_client", return_value=sb):
        with pytest.raises(PermissionError):
            _auth_partner("vida_live_inactive")


def test_auth_partner_monthly_limit_raises():
    from services.api.routers.mcp import _auth_partner

    sb, chain, _ = _sb_mock()
    call_n = 0

    def side():
        nonlocal call_n
        call_n += 1
        if call_n == 1:  # key row
            return MagicMock(data={"id": KEY_ID, "partner_id": PARTNER_ID, "is_active": True, "expires_at": None})
        # partner org — limit exceeded
        return MagicMock(data={
            "id": PARTNER_ID, "name": "X", "tier": "starter",
            "is_active": True,
            "monthly_call_limit": 100, "calls_used_this_month": 100,
            "allowed_features": ["tutor"],
        })

    chain.execute.side_effect = lambda: side()

    with patch("services.api.dependencies_partner.get_supabase_service_client", return_value=sb):
        with pytest.raises(PermissionError, match="rate_limit"):
            _auth_partner("vida_live_over_limit")


# ─────────────────────────────────────────────────────────────────────────────
# _resolve_student unit tests
# ─────────────────────────────────────────────────────────────────────────────

def test_resolve_student_returns_uuid_when_mapped():
    from services.api.routers.mcp import _resolve_student

    expected = str(uuid.uuid4())
    sb, chain, _ = _sb_mock()
    chain.execute.return_value = MagicMock(data={"vidyai_user_id": expected})

    with patch("services.api.routers.mcp.get_supabase_service_client", return_value=sb):
        result = _resolve_student(PARTNER_ID, STUDENT_ID)

    assert result == uuid.UUID(expected)


def test_resolve_student_returns_none_when_not_mapped():
    from services.api.routers.mcp import _resolve_student

    sb, chain, _ = _sb_mock()
    chain.execute.return_value = MagicMock(data=None)

    with patch("services.api.routers.mcp.get_supabase_service_client", return_value=sb):
        result = _resolve_student(PARTNER_ID, "unknown_student")

    assert result is None
