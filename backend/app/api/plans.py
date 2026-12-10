import uuid
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas import MealPlanRequest, MealPlanResponse
from app.core.identity import current_user
from app.db.session import get_db
from app.services.catalog import CATALOG
from app.services.meal_plans import (
    UnsafePlanError,
    generate_and_store,
    get_recent_plans,
    get_stored_plan,
)
from app.services.quota import reserve_generation

router = APIRouter(prefix="/api/v1", tags=["Meal Planning"])


@router.get("/products", response_model=list[str])
def list_products() -> list[str]:
    return sorted(item.name for item in CATALOG.values())


@router.get("/meal-plans", response_model=list[MealPlanResponse])
def list_meal_plans(
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[str, Depends(current_user)],
) -> list[MealPlanResponse]:
    return get_recent_plans(db, user_id)


@router.post("/ai/meal-plans", response_model=MealPlanResponse)
def generate_meal_plan(
    payload: MealPlanRequest,
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[str, Depends(current_user)],
) -> MealPlanResponse:
    reservation = reserve_generation(db, user_id)
    if not reservation.allowed:
        raise HTTPException(status_code=429, detail="Daily generation budget exhausted")
    try:
        return generate_and_store(
            db, payload, user_id=user_id, use_cheap_model=reservation.use_cheap_model
        )
    except UnsafePlanError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="AI provider timeout") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="AI provider error") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="AI provider unavailable") from exc


@router.get("/meal-plans/{plan_id}", response_model=MealPlanResponse)
def read_meal_plan(
    plan_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[str, Depends(current_user)],
) -> MealPlanResponse:
    result = get_stored_plan(db, plan_id, user_id=user_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Meal plan not found")
    return result
