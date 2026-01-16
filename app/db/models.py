from sqlalchemy import BigInteger, Integer, String, Boolean, DateTime, Text, DECIMAL, ForeignKey, JSON, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.base import Base


class User(Base):
    __tablename__ = "users"
    
    id = BigInteger(primary_key=True)  # Telegram ID
    full_name = Text()
    username = Text()
    role = String(20)  # 'worker' | 'admin'
    is_active = Boolean(default=True)
    created_at = DateTime(timezone=True, server_default=func.now())
    
    shifts = relationship("Shift", back_populates="user")
    logs = relationship("Log", back_populates="user")
    
    __table_args__ = (
        CheckConstraint("role IN ('worker', 'admin')", name="check_role"),
    )


class Object(Base):
    __tablename__ = "objects"
    
    id = Integer(primary_key=True, autoincrement=True)
    name = Text()
    address = Text()
    latitude = DECIMAL(9, 6)
    longitude = DECIMAL(9, 6)
    radius_m = Integer(default=100)  # for future zone checking
    is_active = Boolean(default=True)
    created_at = DateTime(timezone=True, server_default=func.now())
    
    shifts = relationship("Shift", back_populates="object")


class Shift(Base):
    __tablename__ = "shifts"
    
    id = Integer(primary_key=True, autoincrement=True)
    user_id = BigInteger(ForeignKey("users.id"), nullable=False)
    object_id = Integer(ForeignKey("objects.id"), nullable=False)
    
    start_time = DateTime(timezone=True)
    end_time = DateTime(timezone=True)
    
    start_latitude = DECIMAL(9, 6)
    start_longitude = DECIMAL(9, 6)
    end_latitude = DECIMAL(9, 6)
    end_longitude = DECIMAL(9, 6)
    
    start_video_file_id = Text()
    end_video_file_id = Text()
    start_video_url = Text()  # S3 URL
    end_video_url = Text()  # S3 URL
    
    duration_minutes = Integer()
    status = String(20)  # 'open' | 'closed' | 'forced_closed'
    
    created_at = DateTime(timezone=True, server_default=func.now())
    
    user = relationship("User", back_populates="shifts")
    object = relationship("Object", back_populates="shifts")
    logs = relationship("Log", back_populates="shift")
    
    __table_args__ = (
        CheckConstraint("status IN ('open', 'closed', 'forced_closed')", name="check_status"),
    )


class Log(Base):
    __tablename__ = "logs"
    
    id = Integer(primary_key=True, autoincrement=True)
    shift_id = Integer(ForeignKey("shifts.id"), nullable=True)
    user_id = BigInteger(ForeignKey("users.id"), nullable=False)
    action = Text()  # start_request, geo_received, video_received, shift_closed, etc.
    timestamp = DateTime(timezone=True, server_default=func.now())
    payload = JSON()
    
    shift = relationship("Shift", back_populates="logs")
    user = relationship("User", back_populates="logs")


class AdminAction(Base):
    __tablename__ = "admin_actions"
    
    id = Integer(primary_key=True, autoincrement=True)
    admin_id = BigInteger(ForeignKey("users.id"), nullable=False)
    target_user_id = BigInteger(ForeignKey("users.id"), nullable=True)
    action = Text()  # add_object, add_user, close_shift, export_report
    timestamp = DateTime(timezone=True, server_default=func.now())
    payload = JSON()


class VideoCleanup(Base):
    __tablename__ = "video_cleanup"
    
    id = Integer(primary_key=True, autoincrement=True)
    file_id = Text()  # Telegram file_id
    shift_id = Integer(ForeignKey("shifts.id"), nullable=False)
    s3_key = Text()  # S3 object key
    delete_after = DateTime(timezone=True, nullable=False)
    deleted = Boolean(default=False)
    deleted_at = DateTime(timezone=True, nullable=True)