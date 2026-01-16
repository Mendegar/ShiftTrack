import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.base import async_session_maker
from app.bot.handlers import shift_router, admin_router
from app.bot.middleware import RoleMiddleware

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def get_db_session() -> AsyncSession:
    """Get database session"""
    async with async_session_maker() as session:
        yield session


async def main():
    """Main bot function"""
    # Initialize bot and dispatcher
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    
    # Initialize Redis storage for FSM
    storage = RedisStorage.from_url(settings.redis_url)
    dp = Dispatcher(storage=storage)
    
    # Create database session middleware
    async def db_middleware(handler, event, data):
        async with async_session_maker() as session:
            data["session"] = session
            data["db_user"] = None  # Will be set by RoleMiddleware
            return await handler(event, data)
    
    # Register middleware
    dp.message.middleware(db_middleware)
    dp.callback_query.middleware(db_middleware)
    
    # Register role middleware
    async def role_middleware_wrapper(handler, event, data):
        session = data.get("session")
        if session:
            middleware = RoleMiddleware(session)
            return await middleware(handler, event, data)
        return await handler(event, data)
    
    dp.message.middleware(role_middleware_wrapper)
    dp.callback_query.middleware(role_middleware_wrapper)
    
    # Register routers
    dp.include_router(shift_router)
    dp.include_router(admin_router)
    
    # Start polling
    logger.info("Bot starting...")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    except Exception as e:
        logger.error(f"Bot error: {e}", exc_info=True)
    finally:
        logger.info("Bot stopped")


if __name__ == "__main__":
    asyncio.run(main())