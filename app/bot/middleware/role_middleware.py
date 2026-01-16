from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.repository import UserRepository


class RoleMiddleware(BaseMiddleware):
    """Middleware to check user roles"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        user = data.get("event_from_user")
        if user:
            user_repo = UserRepository(self.session)
            db_user = await user_repo.get_by_id(user.id)
            
            if not db_user:
                # Create user if doesn't exist
                db_user = await user_repo.create_or_update(
                    user_id=user.id,
                    full_name=user.full_name,
                    username=user.username
                )
            
            data["db_user"] = db_user
        
        return await handler(event, data)


def admin_only(func):
    """Decorator to restrict access to admin users only"""
    async def wrapper(*args, **kwargs):
        db_user = kwargs.get("db_user")
        if not db_user or db_user.role != "admin":
            return
        return await func(*args, **kwargs)
    return wrapper