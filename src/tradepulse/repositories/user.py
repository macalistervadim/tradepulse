from sqlalchemy.ext.asyncio import AsyncSession

from tradepulse.models.user import User
from tradepulse.repositories.base import BaseDAO


class UserRepository(BaseDAO[User]):
    """Репозиторий для работы с сущностью User."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(model=User, session=session)

    async def get_by_email(self, email: str) -> User | None:
        """Поиск пользователя по нормализованному email."""
        return await self.find_one_or_none(email=email.strip().lower())

    async def get_by_username(self, username: str) -> User | None:
        """Поиск пользователя по username."""
        return await self.find_one_or_none(username=username.strip())
