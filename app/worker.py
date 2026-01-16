import asyncio
import logging
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import async_session_maker
from app.db.repository import VideoCleanupRepository
from app.services.s3_service import S3Service

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def cleanup_videos():
    """Background job to delete videos after 14 days"""
    s3_service = S3Service()
    
    async with async_session_maker() as session:
        repo = VideoCleanupRepository(session)
        pending = await repo.get_pending()
        
        logger.info(f"Found {len(pending)} videos to delete")
        
        for cleanup in pending:
            try:
                # Delete from S3
                success = await s3_service.delete_file(cleanup.s3_key)
                
                if success:
                    await repo.mark_deleted(cleanup.id)
                    logger.info(f"Deleted video {cleanup.s3_key} (shift_id: {cleanup.shift_id})")
                else:
                    logger.warning(f"Failed to delete video {cleanup.s3_key}")
                    
            except Exception as e:
                logger.error(f"Error deleting video {cleanup.s3_key}: {e}", exc_info=True)
        
        await session.commit()


async def run_worker():
    """Main worker loop"""
    logger.info("Worker starting...")
    
    while True:
        try:
            await cleanup_videos()
            # Run once per day (86400 seconds)
            await asyncio.sleep(86400)
        except Exception as e:
            logger.error(f"Worker error: {e}", exc_info=True)
            await asyncio.sleep(3600)  # Retry in 1 hour on error


if __name__ == "__main__":
    asyncio.run(run_worker())