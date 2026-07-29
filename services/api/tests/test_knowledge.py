from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.mark.asyncio
async def test_knowledge_search_requires_openrouter(client):
    settings = MagicMock(openrouter_api_key="")
    with patch(
        "services.api.config.get_settings",
        return_value=settings,
    ):
        response = await client.get("/api/v1/knowledge/search?q=newton")

    assert response.status_code == 503
    assert response.json()["detail"]["error"] == "openrouter_key_not_configured"


@pytest.mark.asyncio
async def test_knowledge_search_uses_openrouter_pipeline(client):
    settings = MagicMock(openrouter_api_key="openrouter-test-key")
    search = AsyncMock(return_value=[])
    with patch(
        "services.api.config.get_settings",
        return_value=settings,
    ), patch(
        "services.api.routers.knowledge.knowledge_service.search_knowledge",
        new=search,
    ):
        response = await client.get("/api/v1/knowledge/search?q=newton")

    assert response.status_code == 200
    search.assert_awaited_once()
