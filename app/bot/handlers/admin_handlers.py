from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, Location
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timedelta
import logging
from typing import List

from app.bot.states import AdminStates
from app.bot.keyboards.keyboards import (
    main_menu, admin_menu, cancel_keyboard, active_shifts_keyboard, location_keyboard
)
from app.db.repository import (
    UserRepository, ObjectRepository, ShiftRepository, AdminActionRepository, LogRepository
)
from app.services.google_sheets_service import GoogleSheetsService

logger = logging.getLogger(__name__)
router = Router()


def check_admin(db_user) -> bool:
    """Check if user is admin"""
    return db_user and db_user.role == "admin"


@router.message(F.text == "Админ панель")
async def admin_panel(message: Message, db_user):
    """Show admin panel"""
    if not check_admin(db_user):
        await message.answer("У вас нет доступа к админ панели.")
        return
    
    await message.answer(
        "🔧 Админ панель:",
        reply_markup=admin_menu()
    )


@router.callback_query(F.data == "admin_back")
async def admin_back(callback: CallbackQuery, db_user):
    """Return to main menu from admin panel"""
    await callback.message.edit_text("Главное меню:")
    await callback.message.answer(
        "Главное меню:",
        reply_markup=main_menu(db_user.role)
    )
    await callback.answer()


@router.callback_query(F.data == "admin_add_object")
async def admin_add_object_start(callback: CallbackQuery, state: FSMContext, db_user):
    """Start adding object flow"""
    if not check_admin(db_user):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    await callback.message.edit_text("Введите название объекта:")
    await callback.message.answer(
        "Введите название объекта:",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(AdminStates.adding_object_name)
    await callback.answer()


@router.message(AdminStates.adding_object_name, F.text != "Отмена")
async def admin_add_object_name(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Process object name"""
    await state.update_data(object_name=message.text)
    await message.answer(
        "Введите адрес объекта (или отправьте геолокацию):",
        reply_markup=location_keyboard()
    )
    await state.set_state(AdminStates.adding_object_address)


@router.message(AdminStates.adding_object_address, F.text != "Отмена")
async def admin_add_object_address_text(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Process object address as text"""
    await state.update_data(object_address=message.text)
    await message.answer(
        "Отправьте геолокацию объекта:",
        reply_markup=location_keyboard()
    )
    await state.set_state(AdminStates.adding_object_location)


@router.message(AdminStates.adding_object_address, F.location)
async def admin_add_object_location_direct(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Process location directly from address step"""
    location = message.location
    data = await state.get_data()
    
    object_repo = ObjectRepository(session)
    obj = await object_repo.create(
        name=data["object_name"],
        address=data.get("object_address"),
        latitude=float(location.latitude),
        longitude=float(location.longitude)
    )
    
    admin_repo = AdminActionRepository(session)
    await admin_repo.create(db_user.id, "add_object", payload={"object_id": obj.id})
    
    await message.answer(
        f"✅ Объект '{obj.name}' добавлен!",
        reply_markup=main_menu(db_user.role)
    )
    await state.clear()


@router.message(AdminStates.adding_object_location, F.location)
async def admin_add_object_location(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Process object location"""
    location = message.location
    data = await state.get_data()
    
    object_repo = ObjectRepository(session)
    obj = await object_repo.create(
        name=data["object_name"],
        address=data.get("object_address"),
        latitude=float(location.latitude),
        longitude=float(location.longitude)
    )
    
    admin_repo = AdminActionRepository(session)
    await admin_repo.create(db_user.id, "add_object", payload={"object_id": obj.id})
    
    await message.answer(
        f"✅ Объект '{obj.name}' добавлен!",
        reply_markup=main_menu(db_user.role)
    )
    await state.clear()


@router.callback_query(F.data == "admin_add_worker")
async def admin_add_worker_start(callback: CallbackQuery, state: FSMContext, db_user):
    """Start adding worker flow"""
    if not check_admin(db_user):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    await callback.message.edit_text("Введите Telegram ID работника:")
    await callback.message.answer(
        "Введите Telegram ID работника:",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(AdminStates.adding_worker_user_id)
    await callback.answer()


@router.message(AdminStates.adding_worker_user_id, F.text != "Отмена")
async def admin_add_worker_id(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Process worker user ID"""
    try:
        user_id = int(message.text)
        user_repo = UserRepository(session)
        worker = await user_repo.get_by_id(user_id)
        
        if not worker:
            await message.answer(f"Пользователь с ID {user_id} не найден. Он должен сначала написать боту /start")
            await state.clear()
            return
        
        await user_repo.set_role(user_id, "worker")
        
        admin_repo = AdminActionRepository(session)
        await admin_repo.create(db_user.id, "add_worker", target_user_id=user_id)
        
        await message.answer(
            f"✅ Работник добавлен: {worker.full_name or f'User {user_id}'}",
            reply_markup=main_menu(db_user.role)
        )
        await state.clear()
    except ValueError:
        await message.answer("Неверный формат ID. Введите число.")


@router.callback_query(F.data == "admin_active_shifts")
async def admin_active_shifts(callback: CallbackQuery, session: AsyncSession, db_user):
    """Show active shifts"""
    if not check_admin(db_user):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    shift_repo = ShiftRepository(session)
    shifts = await shift_repo.get_all_active()
    
    if not shifts:
        await callback.message.edit_text("Нет активных смен.")
        await callback.answer()
        return
    
    text = f"Активные смены ({len(shifts)}):\n\n"
    for shift in shifts[:10]:
        user_name = shift.user.full_name or f"User {shift.user.id}"
        object_name = shift.object.name if shift.object else f"Object {shift.object_id}"
        start_time = shift.start_time.strftime("%d.%m.%Y %H:%M") if shift.start_time else "N/A"
        text += f"• {user_name} - {object_name}\n{start_time}\n\n"
    
    await callback.message.edit_text(text)
    await callback.message.answer(
        "Выберите смену для принудительного закрытия:",
        reply_markup=active_shifts_keyboard(shifts)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("close_shift_"))
async def admin_force_close_shift(callback: CallbackQuery, session: AsyncSession, db_user):
    """Force close shift (admin)"""
    if not check_admin(db_user):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    shift_id = int(callback.data.split("_")[2])
    shift_repo = ShiftRepository(session)
    shift = await shift_repo.get_by_id(shift_id)
    
    if not shift or shift.status != "open":
        await callback.answer("Смена не найдена или уже закрыта", show_alert=True)
        return
    
    # Force close (without geo/video validation)
    from datetime import datetime
    shift = await shift_repo.close(
        shift_id=shift_id,
        end_latitude=shift.start_latitude or 0.0,
        end_longitude=shift.start_longitude or 0.0,
        end_video_file_id="forced_close",
        end_video_url="",
        forced=True
    )
    
    admin_repo = AdminActionRepository(session)
    await admin_repo.create(db_user.id, "force_close_shift", target_user_id=shift.user_id, payload={"shift_id": shift_id})
    
    await callback.message.edit_text(f"✅ Смена #{shift_id} принудительно закрыта.")
    await callback.answer()


@router.callback_query(F.data == "admin_export_report")
async def admin_export_report_start(callback: CallbackQuery, state: FSMContext, db_user):
    """Start export report flow"""
    if not check_admin(db_user):
        await callback.answer("Нет доступа", show_alert=True)
        return
    
    await callback.message.edit_text(
        "Введите период для экспорта (например: '7' для последних 7 дней или '2024-01-01 2024-01-31' для диапазона):"
    )
    await callback.message.answer(
        "Введите период (число дней или диапазон дат):",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(AdminStates.export_report_period)
    await callback.answer()


@router.message(AdminStates.export_report_period, F.text != "Отмена")
async def admin_export_report_process(message: Message, state: FSMContext, session: AsyncSession, db_user):
    """Process export report"""
    if not check_admin(db_user):
        await state.clear()
        return
    
    try:
        text = message.text.strip()
        
        # Try to parse as days
        if text.isdigit():
            days = int(text)
            start_date = datetime.utcnow() - timedelta(days=days)
            end_date = datetime.utcnow()
        else:
            # Try to parse as date range
            parts = text.split()
            if len(parts) == 2:
                start_date = datetime.strptime(parts[0], "%Y-%m-%d")
                end_date = datetime.strptime(parts[1], "%Y-%m-%d")
            else:
                await message.answer("Неверный формат. Введите число дней или диапазон дат (YYYY-MM-DD YYYY-MM-DD)")
                return
        
        shift_repo = ShiftRepository(session)
        shifts = await shift_repo.get_by_period(start_date, end_date)
        
        if not shifts:
            await message.answer("За выбранный период нет завершённых смен.")
            await state.clear()
            return
        
        # Export to Google Sheets
        sheets_service = GoogleSheetsService()
        sheet_name = f"Report_{start_date.strftime('%Y-%m-%d')}_{end_date.strftime('%Y-%m-%d')}"
        success = await sheets_service.export_shifts(shifts, sheet_name)
        
        if success:
            admin_repo = AdminActionRepository(session)
            await admin_repo.create(
                db_user.id,
                "export_report",
                payload={"period": text, "shifts_count": len(shifts), "sheet_name": sheet_name}
            )
            
            await message.answer(
                f"✅ Отчёт экспортирован!\n"
                f"Смен: {len(shifts)}\n"
                f"Лист: {sheet_name}",
                reply_markup=main_menu(db_user.role)
            )
        else:
            await message.answer(
                "Ошибка при экспорте. Проверьте настройки Google Sheets.",
                reply_markup=main_menu(db_user.role)
            )
        
        await state.clear()
        
    except Exception as e:
        logger.error(f"Error exporting report: {e}", exc_info=True)
        await message.answer("Произошла ошибка при экспорте. Проверьте формат данных.")
        await state.clear()