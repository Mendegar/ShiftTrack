from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from typing import List, Optional


def main_menu(role: str = "worker") -> ReplyKeyboardMarkup:
    """Main menu keyboard based on user role"""
    if role == "admin":
        keyboard = [
            [KeyboardButton(text="Начать смену"), KeyboardButton(text="Завершить смену")],
            [KeyboardButton(text="Моя история"), KeyboardButton(text="Админ панель")]
        ]
    else:
        keyboard = [
            [KeyboardButton(text="Начать смену"), KeyboardButton(text="Завершить смену")],
            [KeyboardButton(text="Моя история")]
        ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def location_keyboard() -> ReplyKeyboardMarkup:
    """Keyboard for requesting location"""
    keyboard = [[KeyboardButton(text="Отправить геолокацию", request_location=True)]]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True, one_time_keyboard=True)


def objects_keyboard(objects: List) -> InlineKeyboardMarkup:
    """Inline keyboard for selecting objects"""
    buttons = []
    for obj in objects:
        buttons.append([InlineKeyboardButton(text=obj.name, callback_data=f"object_{obj.id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def admin_menu() -> InlineKeyboardMarkup:
    """Admin menu keyboard"""
    keyboard = [
        [InlineKeyboardButton(text="Добавить объект", callback_data="admin_add_object")],
        [InlineKeyboardButton(text="Добавить работника", callback_data="admin_add_worker")],
        [InlineKeyboardButton(text="Активные смены", callback_data="admin_active_shifts")],
        [InlineKeyboardButton(text="Экспорт отчёта", callback_data="admin_export_report")],
        [InlineKeyboardButton(text="Назад", callback_data="admin_back")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def cancel_keyboard() -> ReplyKeyboardMarkup:
    """Cancel action keyboard"""
    keyboard = [[KeyboardButton(text="Отмена")]]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True, one_time_keyboard=True)


def active_shifts_keyboard(shifts: List) -> InlineKeyboardMarkup:
    """Inline keyboard for active shifts (for admin to close)"""
    buttons = []
    for shift in shifts:
        user_name = shift.user.full_name or f"User {shift.user.id}"
        object_name = shift.object.name or f"Object {shift.object.id}"
        text = f"{user_name} - {object_name}"
        buttons.append([InlineKeyboardButton(text=text, callback_data=f"close_shift_{shift.id}")])
    if not buttons:
        buttons.append([InlineKeyboardButton(text="Нет активных смен", callback_data="no_action")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)