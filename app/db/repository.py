from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from typing import Optional, List
from datetime import datetime, timedelta
from app.db.models import User, Object, Shift, Log, AdminAction, VideoCleanup


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def get_by_id(self, user_id: int) -> Optional[User]:
        result = await self.session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()
    
    async def create_or_update(self, user_id: int, full_name: str = None, username: str = None, role: str = "worker") -> User:
        user = await self.get_by_id(user_id)
        if user:
            if full_name:
                user.full_name = full_name
            if username:
                user.username = username
        else:
            user = User(id=user_id, full_name=full_name, username=username, role=role)
            self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user
    
    async def set_role(self, user_id: int, role: str) -> Optional[User]:
        user = await self.get_by_id(user_id)
        if user:
            user.role = role
            await self.session.commit()
            await self.session.refresh(user)
        return user


class ObjectRepository:
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def get_by_id(self, object_id: int) -> Optional[Object]:
        result = await self.session.execute(select(Object).where(Object.id == object_id))
        return result.scalar_one_or_none()
    
    async def get_all_active(self) -> List[Object]:
        result = await self.session.execute(select(Object).where(Object.is_active == True))
        return list(result.scalars().all())
    
    async def create(self, name: str, address: str = None, latitude: float = None, longitude: float = None, radius_m: int = 100) -> Object:
        obj = Object(name=name, address=address, latitude=latitude, longitude=longitude, radius_m=radius_m)
        self.session.add(obj)
        await self.session.commit()
        await self.session.refresh(obj)
        return obj
    
    async def deactivate(self, object_id: int) -> Optional[Object]:
        obj = await self.get_by_id(object_id)
        if obj:
            obj.is_active = False
            await self.session.commit()
            await self.session.refresh(obj)
        return obj


class ShiftRepository:
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def get_active_by_user(self, user_id: int) -> Optional[Shift]:
        result = await self.session.execute(
            select(Shift).where(and_(Shift.user_id == user_id, Shift.status == "open"))
        )
        return result.scalar_one_or_none()
    
    async def get_by_id(self, shift_id: int) -> Optional[Shift]:
        result = await self.session.execute(select(Shift).where(Shift.id == shift_id))
        return result.scalar_one_or_none()
    
    async def create(self, user_id: int, object_id: int, start_latitude: float, start_longitude: float, 
                     start_video_file_id: str, start_video_url: str) -> Shift:
        shift = Shift(
            user_id=user_id,
            object_id=object_id,
            start_time=datetime.utcnow(),
            start_latitude=start_latitude,
            start_longitude=start_longitude,
            start_video_file_id=start_video_file_id,
            start_video_url=start_video_url,
            status="open"
        )
        self.session.add(shift)
        await self.session.commit()
        await self.session.refresh(shift)
        return shift
    
    async def close(self, shift_id: int, end_latitude: float, end_longitude: float, 
                    end_video_file_id: str, end_video_url: str, forced: bool = False) -> Optional[Shift]:
        shift = await self.get_by_id(shift_id)
        if shift:
            shift.end_time = datetime.utcnow()
            shift.end_latitude = end_latitude
            shift.end_longitude = end_longitude
            shift.end_video_file_id = end_video_file_id
            shift.end_video_url = end_video_url
            shift.status = "forced_closed" if forced else "closed"
            
            if shift.start_time and shift.end_time:
                delta = shift.end_time - shift.start_time
                shift.duration_minutes = int(delta.total_seconds() / 60)
            
            await self.session.commit()
            await self.session.refresh(shift)
        return shift
    
    async def get_all_active(self) -> List[Shift]:
        result = await self.session.execute(
            select(Shift).where(Shift.status == "open").order_by(Shift.start_time.desc())
        )
        return list(result.scalars().all())
    
    async def get_by_period(self, start_date: datetime, end_date: datetime) -> List[Shift]:
        result = await self.session.execute(
            select(Shift).where(
                and_(
                    Shift.start_time >= start_date,
                    Shift.start_time <= end_date,
                    Shift.status.in_(["closed", "forced_closed"])
                )
            ).order_by(Shift.start_time.desc())
        )
        return list(result.scalars().all())
    
    async def get_by_user_period(self, user_id: int, start_date: datetime, end_date: datetime) -> List[Shift]:
        result = await self.session.execute(
            select(Shift).where(
                and_(
                    Shift.user_id == user_id,
                    Shift.start_time >= start_date,
                    Shift.start_time <= end_date
                )
            ).order_by(Shift.start_time.desc())
        )
        return list(result.scalars().all())


class LogRepository:
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, user_id: int, action: str, shift_id: int = None, payload: dict = None) -> Log:
        log = Log(user_id=user_id, action=action, shift_id=shift_id, payload=payload)
        self.session.add(log)
        await self.session.commit()
        await self.session.refresh(log)
        return log


class AdminActionRepository:
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, admin_id: int, action: str, target_user_id: int = None, payload: dict = None) -> AdminAction:
        action_record = AdminAction(
            admin_id=admin_id,
            action=action,
            target_user_id=target_user_id,
            payload=payload
        )
        self.session.add(action_record)
        await self.session.commit()
        await self.session.refresh(action_record)
        return action_record


class VideoCleanupRepository:
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, file_id: str, shift_id: int, s3_key: str) -> VideoCleanup:
        delete_after = datetime.utcnow() + timedelta(days=14)
        cleanup = VideoCleanup(
            file_id=file_id,
            shift_id=shift_id,
            s3_key=s3_key,
            delete_after=delete_after
        )
        self.session.add(cleanup)
        await self.session.commit()
        await self.session.refresh(cleanup)
        return cleanup
    
    async def get_pending(self) -> List[VideoCleanup]:
        result = await self.session.execute(
            select(VideoCleanup).where(
                and_(
                    VideoCleanup.deleted == False,
                    VideoCleanup.delete_after <= datetime.utcnow()
                )
            )
        )
        return list(result.scalars().all())
    
    async def mark_deleted(self, cleanup_id: int) -> Optional[VideoCleanup]:
        cleanup = await self.session.get(VideoCleanup, cleanup_id)
        if cleanup:
            cleanup.deleted = True
            cleanup.deleted_at = datetime.utcnow()
            await self.session.commit()
            await self.session.refresh(cleanup)
        return cleanup