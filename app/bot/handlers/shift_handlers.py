from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, Location, VideoNote
from aiogram.fsm.context import FSMContext
from aiogram.filters import Command
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
import logging

from app.bot.states import ShiftStartStates, ShiftEndStates
from app.bot.keyboards.keyboards import (
    main_menu, location_keyboard, objects_keyboard, cancel_keyboard
)
from app.db.repository import (
    UserRepository, ObjectRepository, ShiftRepository, LogRepository, VideoCleanupRepository
)
from app.services.s3_service import S3Service
from app.services.video_service import VideoService

logger = logging.getLogger(__name__)
router = Router()


@router.message(Command("start"))
async def cmd_start(message: Message, db_user):
    """Handle /start command"""
    await message.answer(
        f"Привет, {db_user.full_name or 'пользователь'}!\n\n"
        "Используйте меню для управления сменами.",
        reply_markup=main_menu(db_user.role)
    )


@router.message(F.text == "Начать смену")
async def start_shift_command(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Initiate shift start flow"""
    # Check if user already has active shift
    shift_repo = ShiftRepository(session)
    active_shift = await shift_repo.get_active_by_user(db_user.id)
    
    if active_shift:
        await message.answer("У вас уже есть активная смена. Завершите её перед началом новой.")
        return
    
    # Get available objects
    object_repo = ObjectRepository(session)
    objects = await object_repo.get_all_active()
    
    if not objects:
        await message.answer("Нет доступных объектов. Обратитесь к администратору.")
        return
    
    await message.answer(
        "Выберите объект для начала смены:",
        reply_markup=objects_keyboard(objects)
    )
    await state.set_state(ShiftStartStates.waiting_for_object)


@router.callback_query(F.data.startswith("object_"), ShiftStartStates.waiting_for_object)
async def object_selected(callback: CallbackQuery, state: FSMContext, session: AsyncSession, db_user):
    """Handle object selection"""
    object_id = int(callback.data.split("_")[1])
    
    object_repo = ObjectRepository(session)
    obj = await object_repo.get_by_id(object_id)
    
    if not obj:
        await callback.answer("Объект не найден", show_alert=True)
        await state.clear()
        return
    
    await state.update_data(object_id=object_id, object_name=obj.name)
    
    await callback.message.edit_text(
        f"Объект: {obj.name}\n\nТеперь отправьте геолокацию:"
    )
    await callback.message.answer(
        "Нажмите кнопку для отправки геолокации:",
        reply_markup=location_keyboard()
    )
    await state.set_state(ShiftStartStates.waiting_for_location)
    await callback.answer()


@router.message(ShiftStartStates.waiting_for_location, F.location)
async def location_received_start(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Handle location for shift start"""
    location = message.location
    await state.update_data(
        latitude=location.latitude,
        longitude=location.longitude
    )
    
    await message.answer(
        "Геолокация получена.\n\nТеперь отправьте видео-кружок:",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(ShiftStartStates.waiting_for_video)
    
    # Log action
    log_repo = LogRepository(session)
    await log_repo.create(db_user.id, "geo_received_start")


@router.message(ShiftStartStates.waiting_for_video, F.video_note)
async def video_received_start(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Handle video note for shift start"""
    video_note = message.video_note
    data = await state.get_data()
    
    try:
        # Download and upload video to S3
        video_service = VideoService(message.bot)
        s3_service = S3Service()
        
        video_data = await video_service.download_video_note(video_note.file_id)
        if not video_data:
            await message.answer("Ошибка при обработке видео. Попробуйте ещё раз.")
            return
        
        # Generate S3 key (shift_id unknown yet, use temp)
        s3_key = f"temp/{db_user.id}/start_{video_note.file_id}.mp4"
        video_url = await s3_service.upload_file(video_data, s3_key)
        
        if not video_url:
            await message.answer("Ошибка при загрузке видео. Попробуйте ещё раз.")
            return
        
        # Create shift
        shift_repo = ShiftRepository(session)
        shift = await shift_repo.create(
            user_id=db_user.id,
            object_id=data["object_id"],
            start_latitude=float(data["latitude"]),
            start_longitude=float(data["longitude"]),
            start_video_file_id=video_note.file_id,
            start_video_url=video_url
        )
        
        # Update S3 key with actual shift_id
        correct_s3_key = s3_service.generate_key(shift.id, db_user.id, True, video_note.file_id)
        if correct_s3_key != s3_key:
            # Rename in S3 would require copy+delete, for simplicity we keep temp structure
            pass
        
        # Create video cleanup record
        cleanup_repo = VideoCleanupRepository(session)
        await cleanup_repo.create(video_note.file_id, shift.id, s3_key)
        
        # Log actions
        log_repo = LogRepository(session)
        await log_repo.create(db_user.id, "video_received_start", shift.id)
        await log_repo.create(db_user.id, "shift_opened", shift.id)
        
        await message.answer(
            f"✅ Смена начата!\n"
            f"Объект: {data['object_name']}\n"
            f"Время начала: {shift.start_time.strftime('%Y-%m-%d %H:%M:%S')}",
            reply_markup=main_menu(db_user.role)
        )
        await state.clear()
        
    except Exception as e:
        logger.error(f"Error starting shift: {e}", exc_info=True)
        await message.answer("Произошла ошибка при начале смены. Попробуйте ещё раз.")
        await state.clear()


@router.message(F.text == "Завершить смену")
async def end_shift_command(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Initiate shift end flow"""
    shift_repo = ShiftRepository(session)
    active_shift = await shift_repo.get_active_by_user(db_user.id)
    
    if not active_shift:
        await message.answer("У вас нет активной смены.")
        return
    
    await message.answer(
        "Отправьте геолокацию для завершения смены:",
        reply_markup=location_keyboard()
    )
    await state.set_state(ShiftEndStates.waiting_for_location)
    await state.update_data(shift_id=active_shift.id)


@router.message(ShiftEndStates.waiting_for_location, F.location)
async def location_received_end(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Handle location for shift end"""
    location = message.location
    await state.update_data(
        latitude=location.latitude,
        longitude=location.longitude
    )
    
    await message.answer(
        "Геолокация получена.\n\nТеперь отправьте видео-кружок:",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(ShiftEndStates.waiting_for_video)
    
    log_repo = LogRepository(session)
    data = await state.get_data()
    await log_repo.create(db_user.id, "geo_received_end", data.get("shift_id"))


@router.message(ShiftEndStates.waiting_for_video, F.video_note)
async def video_received_end(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Handle video note for shift end"""
    video_note = message.video_note
    data = await state.get_data()
    shift_id = data["shift_id"]
    
    try:
        # Download and upload video to S3
        video_service = VideoService(message.bot)
        s3_service = S3Service()
        
        video_data = await video_service.download_video_note(video_note.file_id)
        if not video_data:
            await message.answer("Ошибка при обработке видео. Попробуйте ещё раз.")
            return
        
        shift_repo = ShiftRepository(session)
        shift = await shift_repo.get_by_id(shift_id)
        if not shift:
            await message.answer("Смена не найдена.")
            await state.clear()
            return
        
        s3_key = s3_service.generate_key(shift.id, db_user.id, False, video_note.file_id)
        video_url = await s3_service.upload_file(video_data, s3_key)
        
        if not video_url:
            await message.answer("Ошибка при загрузке видео. Попробуйте ещё раз.")
            return
        
        # Close shift
        shift = await shift_repo.close(
            shift_id=shift_id,
            end_latitude=float(data["latitude"]),
            end_longitude=float(data["longitude"]),
            end_video_file_id=video_note.file_id,
            end_video_url=video_url,
            forced=False
        )
        
        # Create video cleanup record
        cleanup_repo = VideoCleanupRepository(session)
        await cleanup_repo.create(video_note.file_id, shift.id, s3_key)
        
        # Log actions
        log_repo = LogRepository(session)
        await log_repo.create(db_user.id, "video_received_end", shift.id)
        await log_repo.create(db_user.id, "shift_closed", shift.id)
        
        duration_str = f"{shift.duration_minutes // 60}ч {shift.duration_minutes % 60}м" if shift.duration_minutes else "N/A"
        
        await message.answer(
            f"✅ Смена завершена!\n"
            f"Время начала: {shift.start_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Время окончания: {shift.end_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Длительность: {duration_str}",
            reply_markup=main_menu(db_user.role)
        )
        await state.clear()
        
    except Exception as e:
        logger.error(f"Error ending shift: {e}", exc_info=True)
        await message.answer("Произошла ошибка при завершении смены. Попробуйте ещё раз.")
        await state.clear()


@router.message(F.text == "Моя история")
async def my_history(message: Message, session: AsyncSession, db_user):
    """Show user's shift history"""
    from datetime import datetime, timedelta
    
    shift_repo = ShiftRepository(session)
    # Get shifts from last 30 days
    start_date = datetime.utcnow() - timedelta(days=30)
    shifts = await shift_repo.get_by_user_period(db_user.id, start_date, datetime.utcnow())
    
    if not shifts:
        await message.answer("У вас пока нет завершённых смен.")
        return
    
    history_text = "📋 Ваши смены (последние 30 дней):\n\n"
    for shift in shifts[:10]:  # Show last 10
        status_emoji = "🟢" if shift.status == "open" else "🔴" if shift.status == "closed" else "⚫"
        object_name = shift.object.name if shift.object else f"Object {shift.object_id}"
        start_time = shift.start_time.strftime("%d.%m.%Y %H:%M") if shift.start_time else "N/A"
        
        if shift.end_time:
            end_time = shift.end_time.strftime("%H:%M")
            duration = f"{shift.duration_minutes // 60}ч {shift.duration_minutes % 60}м" if shift.duration_minutes else "N/A"
            history_text += f"{status_emoji} {object_name}\n{start_time} - {end_time} ({duration})\n\n"
        else:
            history_text += f"{status_emoji} {object_name}\n{start_time} - продолжается\n\n"
    
    await message.answer(history_text)


@router.message(F.text == "Отмена")
async def cancel_action(message: Message, state: FSMContext, db_user):
    """Cancel current action"""
    await state.clear()
    await message.answer("Действие отменено.", reply_markup=main_menu(db_user.role))