"""Initial migration

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create users table
    op.create_table(
        'users',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('full_name', sa.Text(), nullable=True),
        sa.Column('username', sa.Text(), nullable=True),
        sa.Column('role', sa.String(20), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=True, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.CheckConstraint("role IN ('worker', 'admin')", name='check_role'),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create objects table
    op.create_table(
        'objects',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.Text(), nullable=True),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('latitude', sa.DECIMAL(9, 6), nullable=True),
        sa.Column('longitude', sa.DECIMAL(9, 6), nullable=True),
        sa.Column('radius_m', sa.Integer(), nullable=True, server_default='100'),
        sa.Column('is_active', sa.Boolean(), nullable=True, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create shifts table
    op.create_table(
        'shifts',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('object_id', sa.Integer(), nullable=False),
        sa.Column('start_time', sa.DateTime(timezone=True), nullable=True),
        sa.Column('end_time', sa.DateTime(timezone=True), nullable=True),
        sa.Column('start_latitude', sa.DECIMAL(9, 6), nullable=True),
        sa.Column('start_longitude', sa.DECIMAL(9, 6), nullable=True),
        sa.Column('end_latitude', sa.DECIMAL(9, 6), nullable=True),
        sa.Column('end_longitude', sa.DECIMAL(9, 6), nullable=True),
        sa.Column('start_video_file_id', sa.Text(), nullable=True),
        sa.Column('end_video_file_id', sa.Text(), nullable=True),
        sa.Column('start_video_url', sa.Text(), nullable=True),
        sa.Column('end_video_url', sa.Text(), nullable=True),
        sa.Column('duration_minutes', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(20), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.CheckConstraint("status IN ('open', 'closed', 'forced_closed')", name='check_status'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['object_id'], ['objects.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create logs table
    op.create_table(
        'logs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('shift_id', sa.Integer(), nullable=True),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('action', sa.Text(), nullable=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('payload', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(['shift_id'], ['shifts.id'], ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create admin_actions table
    op.create_table(
        'admin_actions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('admin_id', sa.BigInteger(), nullable=False),
        sa.Column('target_user_id', sa.BigInteger(), nullable=True),
        sa.Column('action', sa.Text(), nullable=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('payload', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(['admin_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['target_user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create video_cleanup table
    op.create_table(
        'video_cleanup',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('file_id', sa.Text(), nullable=True),
        sa.Column('shift_id', sa.Integer(), nullable=False),
        sa.Column('s3_key', sa.Text(), nullable=True),
        sa.Column('delete_after', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted', sa.Boolean(), nullable=True, server_default='false'),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['shift_id'], ['shifts.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes
    op.create_index('ix_shifts_user_id', 'shifts', ['user_id'])
    op.create_index('ix_shifts_status', 'shifts', ['status'])
    op.create_index('ix_video_cleanup_delete_after', 'video_cleanup', ['delete_after'])


def downgrade() -> None:
    op.drop_index('ix_video_cleanup_delete_after', table_name='video_cleanup')
    op.drop_index('ix_shifts_status', table_name='shifts')
    op.drop_index('ix_shifts_user_id', table_name='shifts')
    op.drop_table('video_cleanup')
    op.drop_table('admin_actions')
    op.drop_table('logs')
    op.drop_table('shifts')
    op.drop_table('objects')
    op.drop_table('users')