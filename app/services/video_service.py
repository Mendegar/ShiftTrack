from aiogram import Bot
from aiogram.types import VideoNote
import logging
from typing import Optional
import io

logger = logging.getLogger(__name__)


class VideoService:
    def __init__(self, bot: Bot):
        self.bot = bot
    
    async def download_video_note(self, file_id: str) -> Optional[bytes]:
        """Download video note file from Telegram"""
        try:
            file = await self.bot.get_file(file_id)
            file_data = await self.bot.download_file(file.file_path)
            return file_data.read()
        except Exception as e:
            logger.error(f"Failed to download video note: {e}")
            return None