import pytest
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.pool import NullPool

from app.db.base import Base
from app.db.models import User, Object, Shift
from app.db.repository import (
    UserRepository, ObjectRepository, ShiftRepository
)


@pytest.fixture(scope="function")
async def db_session():
    """Create test database session"""
    engine = create_async_engine(
        "postgresql+asyncpg://postgres:postgres@localhost:5432/test_shift_tracking",
        poolclass=NullPool,
        echo=False
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session_maker() as session:
        yield session
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest.mark.asyncio
async def test_user_repository(db_session):
    """Test UserRepository"""
    repo = UserRepository(db_session)
    
    # Create user
    user = await repo.create_or_update(user_id=123456, full_name="Test User", role="worker")
    assert user.id == 123456
    assert user.role == "worker"
    
    # Get user
    found_user = await repo.get_by_id(123456)
    assert found_user is not None
    assert found_user.full_name == "Test User"


@pytest.mark.asyncio
async def test_object_repository(db_session):
    """Test ObjectRepository"""
    repo = ObjectRepository(db_session)
    
    # Create object
    obj = await repo.create(
        name="Test Object",
        address="Test Address",
        latitude=55.7558,
        longitude=37.6173
    )
    assert obj.id is not None
    assert obj.name == "Test Object"
    
    # Get all active
    objects = await repo.get_all_active()
    assert len(objects) > 0


@pytest.mark.asyncio
async def test_shift_repository_one_active(db_session):
    """Test that only one active shift per user"""
    user_repo = UserRepository(db_session)
    user = await user_repo.create_or_update(user_id=123456, full_name="Test User")
    
    object_repo = ObjectRepository(db_session)
    obj = await object_repo.create(name="Test Object", latitude=55.7558, longitude=37.6173)
    
    shift_repo = ShiftRepository(db_session)
    
    # Create first shift
    shift1 = await shift_repo.create(
        user_id=user.id,
        object_id=obj.id,
        start_latitude=55.7558,
        start_longitude=37.6173,
        start_video_file_id="file1",
        start_video_url="url1"
    )
    assert shift1.status == "open"
    
    # Try to get active shift
    active = await shift_repo.get_active_by_user(user.id)
    assert active is not None
    assert active.id == shift1.id
    
    # Close shift
    await shift_repo.close(
        shift_id=shift1.id,
        end_latitude=55.7558,
        end_longitude=37.6173,
        end_video_file_id="file2",
        end_video_url="url2"
    )
    
    # No active shift after close
    active = await shift_repo.get_active_by_user(user.id)
    assert active is None