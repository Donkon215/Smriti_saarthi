from functools import lru_cache
from typing import Any

from supabase import Client, create_client

from ..config import get_settings


class _EmptyResponse:
    data = None


def _required_setting(name: str, value: str) -> str:
    if not value:
        raise RuntimeError(
            f"{name} is required. Copy .env.example to .env and configure local Supabase."
        )
    return value


@lru_cache(maxsize=1)
def get_supabase_service_client() -> Client:
    settings = get_settings()
    url = _required_setting("SUPABASE_URL", settings.supabase_url)
    key = _required_setting(
        "SUPABASE_SERVICE_ROLE_KEY", settings.supabase_service_role_key
    )
    return create_client(url, key)


@lru_cache(maxsize=1)
def get_supabase_anon_client() -> Client:
    settings = get_settings()
    url = _required_setting("SUPABASE_URL", settings.supabase_url)
    key = _required_setting("SUPABASE_ANON_KEY", settings.supabase_anon_key)
    return create_client(url, key)


def ms(query: Any) -> Any:
    result = query.maybe_single().execute()
    return result if result is not None else _EmptyResponse()
