from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.auth import (
    AuthTokenResponse,
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/api", tags=["Auth & Profile"])


@router.post("/auth/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    return auth_service.register_user(db, payload)


@router.post("/auth/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    return auth_service.login_user(db, payload)


@router.get("/profile", response_model=UserResponse)
def get_profile(user: User = Depends(get_current_user)):
    return auth_service._to_user_response(user)


@router.put("/profile", response_model=UserResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return auth_service.update_profile(db, user, payload)


@router.patch("/profile", response_model=UserResponse)
def patch_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return auth_service.update_profile(db, user, payload)


@router.post(
    "/eval/token",
    response_model=EvalTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create isolated evaluator user and return Bearer JWT",
    description=(
        "Automated testing endpoint. Every call creates a brand-new isolated user "
        "with the requested diet, allergens, city, and optional budget, returning a "
        "Bearer token valid for both REST APIs and the /mcp Streamable HTTP endpoint."
    ),
)
def create_eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)):
    return auth_service.create_eval_user_and_token(db, payload)
