from tradepulse.core.security import (
    TokenValidationError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from tradepulse.core.uow import IUnitOfWork
from tradepulse.models.user import User
from tradepulse.schemas.token import RefreshTokenRequest, TokenPair
from tradepulse.schemas.user import UserLogin, UserRegister


class AuthError(Exception):
    """Базовое исключение сервисного слоя аутентификации."""


class UserAlreadyExistsError(AuthError):
    """Пользователь с указанным email или username уже существует."""


class InvalidCredentialsError(AuthError):
    """Переданы неверные учетные данные для входа."""


class InactiveUserError(AuthError):
    """Учетная запись пользователя деактивирована."""


class InvalidTokenError(AuthError):
    """Некорректный, просроченный или неподходящий по типу токен."""


class AuthService:
    """Сервис регистрации, аутентификации и управления JWT-токенами."""

    def __init__(self, uow: IUnitOfWork) -> None:
        self._uow = uow

    async def register(self, payload: UserRegister) -> User:
        """Регистрирует нового пользователя после проверки уникальности email и username."""
        normalized_email = payload.email.strip().lower()
        normalized_username = payload.username.strip()

        existing_by_email = await self._uow.users.get_by_email(normalized_email)
        if existing_by_email is not None:
            raise UserAlreadyExistsError(
                f"Пользователь с email '{normalized_email}' уже зарегистрирован"
            )

        existing_by_username = await self._uow.users.get_by_username(
            normalized_username
        )
        if existing_by_username is not None:
            raise UserAlreadyExistsError(
                f"Пользователь с username '{normalized_username}' уже зарегистрирован"
            )

        password_hash = hash_password(payload.password)
        user = await self._uow.users.add(
            email=normalized_email,
            username=normalized_username,
            hashed_password=password_hash,
            is_active=True,
        )
        return user

    async def authenticate(self, payload: UserLogin) -> User:
        """Проверяет логин (email или username) и пароль пользователя."""
        raw_login = payload.login.strip()
        user: User | None = None

        if "@" in raw_login:
            user = await self._uow.users.get_by_email(raw_login.lower())
        else:
            user = await self._uow.users.get_by_username(raw_login)

        if user is None or not verify_password(payload.password, user.hashed_password):
            raise InvalidCredentialsError("Неверный логин или пароль")

        if not user.is_active:
            raise InactiveUserError("Учетная запись пользователя деактивирована")

        return user

    def issue_token_pair(self, user: User) -> TokenPair:
        """Формирует пару access- и refresh-токенов для пользователя."""
        access_token = create_access_token(user_id=user.id)
        refresh_token = create_refresh_token(user_id=user.id)
        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
        )

    async def refresh(self, payload: RefreshTokenRequest) -> TokenPair:
        """Проверяет refresh-токен и выпускает новую пару токенов."""
        try:
            token_payload = decode_token(
                payload.refresh_token,
                expected_type="refresh",
            )
        except TokenValidationError as exc:
            raise InvalidTokenError(str(exc)) from exc

        subject = token_payload.get("sub")
        if not isinstance(subject, str) or not subject.isdigit():
            raise InvalidTokenError("Некорректный идентификатор пользователя в токене")

        user_id = int(subject)
        user = await self._uow.users.get_by_id(user_id)
        if user is None:
            raise InvalidTokenError("Пользователь для данного токена не найден")

        if not user.is_active:
            raise InactiveUserError("Учетная запись пользователя деактивирована")

        return self.issue_token_pair(user)
