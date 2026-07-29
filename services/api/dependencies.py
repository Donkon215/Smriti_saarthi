import logging
import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .utils.supabase_client import get_supabase_service_client

logger = logging.getLogger(__name__)
security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)] = None,
) -> dict:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "missing_token", "code": "AUTH_REQUIRED"},
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        response = get_supabase_service_client().auth.get_user(credentials.credentials)
        user = response.user if response else None
        if user is None:
            raise ValueError("Supabase returned no user")
        return {
            "id": uuid.UUID(str(user.id)),
            "email": user.email or "",
        }
    except HTTPException:
        raise
    except Exception:
        logger.info("Rejected invalid Supabase access token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "invalid_token", "code": "INVALID_ACCESS_TOKEN"},
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user_id(
    user: Annotated[dict, Depends(get_current_user)],
) -> uuid.UUID:
    return user["id"]


async def require_pro(
    user: Annotated[dict, Depends(get_current_user)],
) -> dict:
    client = get_supabase_service_client()
    profile = (
        client.table("profiles")
        .select("subscription_tier")
        .eq("id", str(user["id"]))
        .maybe_single()
        .execute()
    )
    if not profile or not profile.data or profile.data.get("subscription_tier") == "free":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "upgrade_required", "code": "PRO_REQUIRED"},
        )
    return user


CurrentUser = Annotated[dict, Depends(get_current_user)]
CurrentUserID = Annotated[uuid.UUID, Depends(get_current_user_id)]
