import logging
from datetime import datetime, timedelta
from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext

from src.config import config
from src.states.booking import BookingStates
from src.database.queries import (
    save_booking,
    get_user_bookings,
    cancel_booking,
    get_available_slots
)
from src.keyboards.client import (
    client_menu,
    services_kb,
    get_dates_kb,
    get_time_kb,
    confirm_kb
)
from src.utils.validators import validate_phone
from src.services.slot_service import SlotService

router = Router()
logger = logging.getLogger(__name__)


# ============================================================
# О НАС
# ============================================================

@router.message(F.text == "❓ О нас")
async def about(message: types.Message):
    await message.answer(
        f"✂️ **Салон красоты «{config.SALON_NAME}»**\n"
        f"📍 {config.SALON_ADDRESS}\n"
        f"🕐 Часы работы: {config.SALON_WORK_HOURS}\n\n"
        "💇‍♂️ Мы работаем с 2015 года. В нашей команде — 5 мастеров с опытом от 5 лет.\n"
        "Используем только профессиональную косметику и стерильные инструменты.\n\n"
        "Записаться можно прямо сейчас — нажмите ✂️ Записаться!"
    )


# ============================================================
# КОНТАКТЫ
# ============================================================

@router.message(F.text == "📞 Контакты")
async def contacts(message: types.Message):
    await message.answer(
        f"📞 **Телефон**: {config.SALON_PHONE}\n"
        f"📍 **Адрес**: {config.SALON_ADDRESS}\n"
        f"🕐 **Часы работы**: {config.SALON_WORK_HOURS}\n\n"
        "Мы в соцсетях:\n"
        "📷 Instagram: @salon_lokon\n"
        "📱 Telegram: @salon_lokon_chat"
    )


# ============================================================
# МОИ ЗАПИСИ
# ============================================================

@router.message(F.text == "📋 Мои записи")
async def my_bookings(message: types.Message):
    bookings = get_user_bookings(message.from_user.id)
    
    if not bookings:
        await message.answer(
            "🔍 У вас пока нет активных записей.\n"
            "Хотите записаться? Нажмите ✂️ Записаться!"
        )
        return
    
    text = "📋 **Ваши последние записи:**\n\n"
    for booking_id, service, date, time in bookings:
        text += f"🆔 #{booking_id}\n"
        text += f"✂️ {service}\n"
        text += f"📅 {date} в {time}\n\n"
    
    # Кнопка для отмены последней записи
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    last_id = bookings[0][0]
    cancel_btn = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❌ Отменить последнюю запись", callback_data=f"cancel_{last_id}")]
        ]
    )
    
    await message.answer(text, reply_markup=cancel_btn)


# ============================================================
# ОТМЕНА ЗАПИСИ
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("cancel_"))
async def cancel_booking_callback(callback: types.CallbackQuery):
    booking_id = int(callback.data.replace("cancel_", ""))
    user_id = callback.from_user.id
    
    if cancel_booking(booking_id, user_id):
        await callback.message.edit_text(
            "✅ Запись успешно отменена!",
            reply_markup=None
        )
    else:
        await callback.message.edit_text(
            "❌ Не удалось отменить запись. Возможно, она уже была отменена.",
            reply_markup=None
        )
    await callback.answer()


# ============================================================
# ЗАПИСАТЬСЯ (ШАГ 1: УСЛУГА)
# ============================================================

@router.message(F.text == "✂️ Записаться")
async def start_booking(message: types.Message, state: FSMContext):
    await state.set_state(BookingStates.service)
    await message.answer(
        "✂️ **Выберите услугу:**",
        reply_markup=services_kb
    )


# ============================================================
# ШАГ 2: ТЕЛЕФОН
# ============================================================

@router.callback_query(BookingStates.service)
async def process_service(callback: types.CallbackQuery, state: FSMContext):
    service_map = {
        "service_men": "Мужская стрижка",
        "service_women": "Женская стрижка",
        "service_color": "Окрашивание",
        "service_care": "Уход за волосами",
        "service_other": "Другое"
    }
    service = service_map.get(callback.data, "Не указано")
    await state.update_data(service=service)
    await state.set_state(BookingStates.phone)
    
    await callback.message.edit_text(
        f"✅ Вы выбрали: **{service}**\n\n"
        f"📱 Введите ваш номер телефона:\n"
        f"_(в формате +7XXXXXXXXXX или 80XXXXXXXXX)_"
    )
    await callback.answer()


# ============================================================
# ШАГ 3: ДАТА
# ============================================================

@router.message(BookingStates.phone)
async def process_phone(message: types.Message, state: FSMContext):
    phone = message.text.strip()
    
    if not validate_phone(phone):
        await message.answer(
            "⚠️ Некорректный номер. Введите номер в формате:\n"
            "Пример: +7 999 123-45-67 или 8 999 123-45-67"
        )
        return
    
    await state.update_data(phone=phone)
    await state.set_state(BookingStates.date)
    
    await message.answer(
        "📅 **Выберите удобную дату:**",
        reply_markup=get_dates_kb()
    )


# ============================================================
# ШАГ 4: ВРЕМЯ (исправлено — остаёмся в состоянии date, если нет слотов)
# ============================================================

@router.callback_query(BookingStates.date)
async def process_date(callback: types.CallbackQuery, state: FSMContext):
    date_map = {}
    for i in range(5):
        d = datetime.now() + timedelta(days=i)
        date_map[f"date_{i}"] = d.strftime("%d.%m.%Y")
    
    date_str = date_map.get(callback.data, "Сегодня")
    await state.update_data(date=date_str)
    
    # Проверяем, есть ли доступные слоты на эту дату
    available_slots = get_available_slots(date_str)
    
    if not available_slots:
        # Остаёмся в состоянии выбора даты, чтобы клиент мог выбрать другую
        await state.set_state(BookingStates.date)
        await callback.message.edit_text(
            f"📅 Дата: **{date_str}**\n\n"
            "😔 К сожалению, на эту дату нет свободных слотов.\n"
            "Пожалуйста, выберите другую дату:",
            reply_markup=get_dates_kb()
        )
        await callback.answer()
        return
    
    # Если слоты есть — переходим к выбору времени
    await state.set_state(BookingStates.time)
    
    # Показываем доступные слоты
    await callback.message.edit_text(
        f"📅 Дата: **{date_str}**\n\n"
        f"🕐 **Выберите удобное время:**",
        reply_markup=get_time_kb(date_str)
    )
    await callback.answer()


# ============================================================
# ШАГ 5: ПОДТВЕРЖДЕНИЕ
# ============================================================

@router.callback_query(BookingStates.time, lambda c: c.data and c.data.startswith("time_"))
async def process_time(callback: types.CallbackQuery, state: FSMContext):
    """Обработчик выбора времени. Срабатывает только на callback с time_."""
    # Извлекаем время из callback_data (формат: "time_14:00")
    time = callback.data.replace("time_", "")
    await state.update_data(time=time)
    
    data = await state.get_data()
    service = data.get('service', 'Не указано')
    date_str = data.get('date', 'Не указана')
    phone = data.get('phone', 'Не указан')
    
    await callback.message.edit_text(
        f"📝 **Проверьте данные записи:**\n\n"
        f"✂️ Услуга: {service}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {time}\n"
        f"📱 Телефон: {phone}\n\n"
        "Всё верно?",
        reply_markup=confirm_kb
    )
    await callback.answer()


# ============================================================
# ФИНАЛ: СОХРАНЕНИЕ ЗАПИСИ
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("confirm_"))
async def confirm_booking(callback: types.CallbackQuery, state: FSMContext):
    if callback.data == "confirm_no":
        await state.clear()
        await callback.message.edit_text(
            "❌ Запись отменена. Если передумаете — нажмите ✂️ Записаться.",
            reply_markup=None
        )
        await callback.answer()
        return
    
    # confirm_yes
    data = await state.get_data()
    user_id = callback.from_user.id
    username = callback.from_user.username or "Не указан"
    service = data.get('service')
    phone = data.get('phone')
    date_str = data.get('date')
    time = data.get('time')
    
    # Проверяем, что все данные есть
    if not all([service, phone, date_str, time]):
        await callback.message.edit_text(
            "❌ Ошибка: не все данные заполнены. Попробуйте записаться заново.",
            reply_markup=None
        )
        await state.clear()
        await callback.answer()
        return
    
    # Повторно проверяем, что слот ещё свободен
    available_slots = get_available_slots(date_str)
    if time not in available_slots:
        await callback.message.edit_text(
            "⚠️ К сожалению, выбранный слот уже занят.\n"
            "Пожалуйста, выберите другое время.",
            reply_markup=None
        )
        await state.clear()
        await callback.answer()
        return
    
    # Сохраняем запись
    booking_id = save_booking(user_id, username, phone, service, date_str, time)
    
    # Сообщение клиенту
    await callback.message.edit_text(
        f"✅ **Вы успешно записаны!**\n\n"
        f"✂️ Услуга: {service}\n"
        f"📅 Дата: {date_str}\n"
        f"🕐 Время: {time}\n"
        f"📱 Телефон: {phone}\n\n"
        f"📍 Адрес: {config.SALON_ADDRESS}\n"
        f"📞 Контакт: {config.SALON_PHONE}\n\n"
        f"🆔 Номер записи: #{booking_id}\n\n"
        "Ждём вас! 🥰",
        reply_markup=None
    )
    
    # Уведомление всем админам
    for admin_id in config.ADMIN_IDS:
        try:
            await callback.bot.send_message(
                admin_id,
                f"🆕 **НОВАЯ ЗАПИСЬ!**\n\n"
                f"👤 Клиент: @{username} (ID: {user_id})\n"
                f"📞 Телефон: {phone}\n"
                f"✂️ Услуга: {service}\n"
                f"📅 Дата: {date_str}\n"
                f"🕐 Время: {time}\n"
                f"🆔 Номер записи: #{booking_id}"
            )
        except Exception as e:
            logger.warning(f"Не удалось уведомить админа {admin_id}: {e}")
    
    await state.clear()
    await callback.answer()
    
    # Возвращаем главное меню
    await callback.bot.send_message(
        callback.from_user.id,
        "Главное меню:",
        reply_markup=client_menu
    )


# ============================================================
# КНОПКА "НАЗАД" ПРИ ВЫБОРЕ ВРЕМЕНИ
# ============================================================

@router.callback_query(lambda c: c.data == "back_to_date")
async def back_to_date(callback: types.CallbackQuery, state: FSMContext):
    """Возвращает к выбору даты."""
    await state.set_state(BookingStates.date)
    await callback.message.edit_text(
        "📅 **Выберите удобную дату:**",
        reply_markup=get_dates_kb()
    )
    await callback.answer()