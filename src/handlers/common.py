# src/handlers/common.py

import logging
from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from src.config import config
from src.keyboards.client import client_menu, admin_client_menu
from src.keyboards.admin import admin_menu

router = Router()
logger = logging.getLogger(__name__)


# ============================================================
# СТАРТ
# ============================================================

@router.message(Command("start"))
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    
    if user_id in config.ADMIN_IDS:
        await message.answer(
            f"👋 Добро пожаловать в админ-панель салона «{config.SALON_NAME}»!\n\n"
            "Выберите действие:",
            reply_markup=admin_menu
        )
    else:
        await message.answer(
            f"👋 Добро пожаловать в салон красоты «{config.SALON_NAME}»!\n\n"
            "Я помогу вам записаться на процедуру за 2 минуты.\n"
            "Выберите действие в меню ниже:",
            reply_markup=client_menu
        )


# ============================================================
# ПОМОЩЬ
# ============================================================

@router.message(Command("help"))
async def cmd_help(message: types.Message):
    user_id = message.from_user.id
    is_admin = user_id in config.ADMIN_IDS
    
    help_text = (
        "❓ **Помощь по боту**\n\n"
        "📌 Доступные команды:\n"
        "/start — запустить бота\n"
        "/help — эта справка\n\n"
        "📌 Для клиентов:\n"
        "✂️ Записаться — пройти сценарий записи\n"
        "📋 Мои записи — посмотреть свои записи\n"
        "❓ О нас — информация о салоне\n"
        "📞 Контакты — контакты салона"
    )
    
    if is_admin:
        help_text += (
            "\n\n📌 Для администраторов:\n"
            "/bookings — все записи\n"
            "/stats — статистика\n"
            "🕐 Управление слотами — включение/отключение слотов"
        )
    
    await message.answer(help_text)


# ============================================================
# ОТМЕНА (прерывание сценария)
# ============================================================

@router.message(F.text == "❌ Отмена")
@router.message(F.text == "⬅️ Назад")
async def cancel_action(message: types.Message, state: FSMContext):
    current_state = await state.get_state()
    user_id = message.from_user.id
    
    if current_state:
        await state.clear()
        if user_id in config.ADMIN_IDS:
            await message.answer(
                "✅ Действие отменено.",
                reply_markup=admin_menu
            )
        else:
            await message.answer(
                "✅ Действие отменено.",
                reply_markup=client_menu
            )
    else:
        if user_id in config.ADMIN_IDS:
            await message.answer(
                "Главное меню:",
                reply_markup=admin_menu
            )
        else:
            await message.answer(
                "Главное меню:",
                reply_markup=client_menu
            )


# ============================================================
# НЕИЗВЕСТНЫЕ СООБЩЕНИЯ (только для НЕ-админов)
# ============================================================

@router.message(F.text)
async def unknown_message(message: types.Message, state: FSMContext):
    """Обработка сообщений, которые не попали в другие хендлеры."""
    # Если пользователь — админ, пропускаем сообщение
    if message.from_user.id in config.ADMIN_IDS:
        return
    
    current_state = await state.get_state()
    
    if current_state:
        await message.answer(
            "⚠️ Вы находитесь в процессе записи.\n"
            "Пожалуйста, следуйте инструкциям бота."
        )
    else:
        await message.answer(
            "⚠️ Я не понимаю эту команду.\n"
            "Пожалуйста, используйте кнопки меню.",
            reply_markup=client_menu
        )