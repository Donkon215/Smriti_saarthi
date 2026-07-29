import uuid

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from ..dependencies import CurrentUser, CurrentUserID
from ..models.schemas import (
    OnboardRequest,
    ProfileUpdateRequest,
    SubscriptionCreateRequest,
)
from ..services.planner_service import generate_initial_plan
from ..utils.supabase_client import get_supabase_service_client

router = APIRouter()


class AuthResponse(BaseModel):
    id: uuid.UUID
    email: str


SUBSCRIPTION_FEATURES = {
    "free": ["planner", "retention", "mcq", "knowledge"],
    "pro": ["planner", "retention", "mcq", "knowledge", "tutor", "content"],
    "enterprise": [
        "planner",
        "retention",
        "mcq",
        "knowledge",
        "tutor",
        "content",
    ],
}


@router.get("/me", response_model=AuthResponse)
async def get_me(user: CurrentUser):
    return {"id": user["id"], "email": user["email"]}


@router.post("/onboard", status_code=status.HTTP_201_CREATED)
async def onboard(body: OnboardRequest, user_id: CurrentUserID):
    client = get_supabase_service_client()
    existing = (
        client.table("profiles")
        .select("onboarding_completed")
        .eq("id", str(user_id))
        .maybe_single()
        .execute()
    )
    if existing and existing.data and existing.data.get("onboarding_completed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "already_onboarded",
                "code": "ONBOARDING_COMPLETE",
            },
        )

    profile_values = body.model_dump(mode="json")
    profile_values["onboarding_completed"] = True
    client.table("profiles").update(profile_values).eq("id", str(user_id)).execute()
    client.table("revision_streaks").upsert(
        {"user_id": str(user_id)}, on_conflict="user_id"
    ).execute()

    plan = await generate_initial_plan(
        user_id=user_id,
        exam_type=body.exam_target,
        exam_date=body.exam_date,
        daily_hours=body.daily_study_hours,
    )
    profile = (
        client.table("profiles")
        .select("*")
        .eq("id", str(user_id))
        .maybe_single()
        .execute()
    )
    return {
        "profile": profile.data if profile else None,
        "plan_id": plan.get("id"),
    }


@router.get("/profile")
async def get_profile(user_id: CurrentUserID):
    client = get_supabase_service_client()
    profile = (
        client.table("profiles")
        .select("*")
        .eq("id", str(user_id))
        .maybe_single()
        .execute()
    )
    if not profile or not profile.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "profile_not_found", "code": "PROFILE_NOT_FOUND"},
        )

    subscription = (
        client.table("subscriptions")
        .select("*")
        .eq("user_id", str(user_id))
        .eq("is_active", True)
        .maybe_single()
        .execute()
    )
    streak = (
        client.table("revision_streaks")
        .select("*")
        .eq("user_id", str(user_id))
        .maybe_single()
        .execute()
    )
    return {
        "profile": profile.data,
        "subscription": subscription.data if subscription else None,
        "streak": streak.data if streak else None,
    }


@router.patch("/profile")
async def update_profile(body: ProfileUpdateRequest, user_id: CurrentUserID):
    values = body.model_dump(mode="json", exclude_none=True)
    if not values:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "no_changes", "code": "EMPTY_UPDATE"},
        )

    result = (
        get_supabase_service_client()
        .table("profiles")
        .update(values)
        .eq("id", str(user_id))
        .execute()
    )
    profile = result.data[0] if result.data else None
    return {"profile": profile}


@router.get("/subscription")
async def get_subscription(user_id: CurrentUserID):
    client = get_supabase_service_client()
    profile = (
        client.table("profiles")
        .select("subscription_tier")
        .eq("id", str(user_id))
        .maybe_single()
        .execute()
    )
    subscription = (
        client.table("subscriptions")
        .select("*")
        .eq("user_id", str(user_id))
        .eq("is_active", True)
        .maybe_single()
        .execute()
    )
    tier = (profile.data or {}).get("subscription_tier", "free")
    return {
        "tier": tier,
        "subscription": subscription.data if subscription else None,
        "features_unlocked": SUBSCRIPTION_FEATURES.get(tier, []),
    }


@router.post("/subscription/create", status_code=status.HTTP_501_NOT_IMPLEMENTED)
async def create_subscription(body: SubscriptionCreateRequest, user_id: CurrentUserID):
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail={
            "error": "billing_not_implemented",
            "code": "BILLING_NOT_IMPLEMENTED",
        },
    )
