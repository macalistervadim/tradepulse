from fastapi import APIRouter, HTTPException, status

from tradepulse.api.dependencies import AuthServiceDep, CurrentUserDep
from tradepulse.schemas.token import RefreshTokenRequest, TokenPair
from tradepulse.schemas.user import UserLogin, UserRegister, UserResponse
from tradepulse.services.auth import (
    InactiveUserError,
    InvalidCredentialsError,
    InvalidTokenError,
    UserAlreadyExistsError,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация нового пользователя",
)
async def register(
    payload: UserRegister,
    auth_service: AuthServiceDep,
) -> UserResponse:
    try:
        user = await auth_service.register(payload)
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return UserResponse.model_validate(user)


@router.post(
    "/login",
    response_model=TokenPair,
    summary="Вход в систему и получение пары JWT-токенов",
)
async def login(
    payload: UserLogin,
    auth_service: AuthServiceDep,
) -> TokenPair:
    try:
        user = await auth_service.authenticate(payload)
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except InactiveUserError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    return auth_service.issue_token_pair(user)


@router.post(
    "/refresh",
    response_model=TokenPair,
    summary="Обновление пары токенов по refresh-токену",
)
async def refresh_tokens(
    payload: RefreshTokenRequest,
    auth_service: AuthServiceDep,
) -> TokenPair:
    try:
        return await auth_service.refresh(payload)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except InactiveUserError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Профиль текущего аутентифицированного пользователя",
)
async def read_current_user(current_user: CurrentUserDep) -> UserResponse:
    return UserResponse.model_validate(current_user)
