from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from tradepulse.core.database import get_db_session
from tradepulse.core.security import TokenValidationError, decode_token
from tradepulse.core.uow import IUnitOfWork, UnitOfWork
from tradepulse.models.user import User
from tradepulse.repositories.asset import AssetRepository
from tradepulse.services.auth import AuthService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

# Инъекция базовой сессии
SessionDep = Annotated[AsyncSession, Depends(get_db_session)]


def get_asset_repository(session: SessionDep) -> AssetRepository:
    """Провайдер экземпляра AssetRepository с текущей сессией запроса."""
    return AssetRepository(session=session)


async def get_uow() -> AsyncGenerator[IUnitOfWork]:
    """Генератор единицы работы (Unit of Work) на время обработки запроса."""
    uow = UnitOfWork()
    async with uow:
        yield uow


def get_redis(request: Request) -> Redis | None:
    """Возвращает асинхронный клиент Redis из состояния приложения."""
    return getattr(request.app.state, "redis", None)


# Типизированный псевдоним зависимости для чистой инъекции в контроллеры и сервисы
UOWDep = Annotated[IUnitOfWork, Depends(get_uow)]


# Готовый типизированный псевдоним зависимости для использования в роутерах
AssetRepoDep = Annotated[AssetRepository, Depends(get_asset_repository)]


def get_auth_service(uow: UOWDep) -> AuthService:
    """Создает экземпляр AuthService в рамках текущей транзакции UoW."""
    return AuthService(uow=uow)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    uow: UOWDep,
) -> User:
    """Проверяет access-токен и возвращает ORM-модель текущего пользователя."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Недействительные или просроченные учетные данные",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_token(token, expected_type="access")
    except TokenValidationError as exc:
        raise credentials_exception from exc

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdigit():
        raise credentials_exception

    user = await uow.users.get_by_id(int(subject))
    if user is None:
        raise credentials_exception

    return user


async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Гарантирует, что учетная запись пользователя активна."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Учетная запись деактивирована",
        )
    return current_user


CurrentUserDep = Annotated[User, Depends(get_current_active_user)]
