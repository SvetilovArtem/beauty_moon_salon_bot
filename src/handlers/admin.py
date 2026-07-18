import logging
from datetime import datetime, timedelta
from aiogram import Router, types, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from src.config import config
from src.database.queries import (
    get_all_bookings,
    get_today_bookings,
    get_statistics,
    get_all_slots_for_date,
    toggle_slot_status,
    has_booking_on_slot,
    get_connection,
    cancel_booking
)
from src.keyboards.admin import admin_menu
from src.keyboards.client import admin_client_menu, client_menu
from src.services.slot_service import SlotService

router = Router()
logger = logging.getLogger(__name__)


def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


# ============================================================
# КОМАНДЫ
# ============================================================

@router.message(Command("bookings"))
async def cmd_all_bookings(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещён.")
        return
    
    bookings = get_all_bookings(status='active', limit=30)
    if not bookings:
        await message.answer("📭 Нет активных записей.")
        return
    
    text = "📊 **Активные записи (последние 30):**\n\n"
    buttons = []
    
    for b in bookings:
        booking_id = b[0]
        username = b[2] or 'anon'
        phone = b[3]
        service = b[4]
        date = b[5]
        time = b[6]
        
        text += f"🆔 #{booking_id} | @{username} | {phone}\n"
        text += f"   ✂️ {service} | 📅 {date} {time}\n\n"
        
        buttons.append([InlineKeyboardButton(
            text=f"❌ Отклонить запись #{booking_id}",
            callback_data=f"admin_reject_booking_{booking_id}"
        )])
    
    await message.answer(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )


@router.message(Command("stats"))
async def cmd_stats(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещён.")
        return
    
    stats = get_statistics()
    await message.answer(
        f"📊 **Статистика салона:**\n\n"
        f"📌 Всего записей: {stats['total']}\n"
        f"✅ Активных: {stats['active']}\n"
        f"❌ Отменённых: {stats['cancelled']}\n"
        f"📅 На сегодня: {stats['today']}"
    )


# ============================================================
# АДМИН-МЕНЮ (кнопки)
# ============================================================

@router.message(F.text.contains("Все записи"))
async def admin_all_bookings(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещён.")
        return
    
    bookings = get_all_bookings(status='active', limit=30)
    if not bookings:
        await message.answer("📭 Нет активных записей.")
        return
    
    text = "📊 **Активные записи (последние 30):**\n\n"
    buttons = []
    
    for b in bookings:
        booking_id = b[0]
        username = b[2] or 'anon'
        phone = b[3]
        service = b[4]
        date = b[5]
        time = b[6]
        
        text += f"🆔 #{booking_id} | @{username} | {phone}\n"
        text += f"   ✂️ {service} | 📅 {date} {time}\n\n"
        
        buttons.append([InlineKeyboardButton(
            text=f"❌ Отклонить запись #{booking_id}",
            callback_data=f"admin_reject_booking_{booking_id}"
        )])
    
    await message.answer(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )


@router.message(F.text.contains("Сегодняшние записи"))
async def admin_today_bookings(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещён.")
        return
    
    bookings = get_today_bookings()
    if not bookings:
        await message.answer("📭 На сегодня записей нет.")
        return
    
    text = f"📅 **Записи на сегодня ({datetime.now().strftime('%d.%m.%Y')}):**\n\n"
    for b in bookings:
        text += f"🆔 #{b[0]} | @{b[2] or 'anon'} | {b[3]}\n"
        text += f"   ✂️ {b[4]} | 🕐 {b[5]}\n\n"
    
    await message.answer(text)


@router.message(F.text.contains("Статистика"))
async def admin_statistics(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещён.")
        return
    
    stats = get_statistics()
    await message.answer(
        f"📊 **Статистика салона:**\n\n"
        f"📌 Всего записей: {stats['total']}\n"
        f"✅ Активных: {stats['active']}\n"
        f"❌ Отменённых: {stats['cancelled']}\n"
        f"📅 На сегодня: {stats['today']}"
    )


@router.message(F.text.contains("Управление слотами"))
async def admin_slots_menu(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещён.")
        return
    
    pending_dates = SlotService.get_pending_dates()
    
    text = "🕐 **Управление слотами**\n\n"
    
    if pending_dates:
        text += f"⏳ **Ожидают подтверждения:** {len(pending_dates)} дней\n"
        text += f"📅 {', '.join(pending_dates[:5])}\n"
        if len(pending_dates) > 5:
            text += f"   и ещё {len(pending_dates) - 5} дней\n"
        text += "\nВыберите дату для просмотра и редактирования:\n"
    else:
        text += "✅ Все слоты подтверждены.\n"
        text += "Новые слоты появятся через 14 дней.\n\n"
        text += "Выберите дату для просмотра:\n"
    
    await message.answer(text, reply_markup=get_admin_slots_date_kb())


@router.message(F.text.contains("В клиентское меню"))
async def admin_back_to_client(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещён.")
        return
    
    await message.answer(
        "Вы переключились в режим клиента.\n"
        "Для возврата нажмите «🔙 В админ-панель».",
        reply_markup=admin_client_menu
    )


@router.message(F.text.contains("В админ-панель"))
async def admin_back_to_admin_panel(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещён.")
        return
    
    await message.answer(
        f"👋 Добро пожаловать в админ-панель салона «{config.SALON_NAME}»!\n\n"
        "Выберите действие:",
        reply_markup=admin_menu
    )


# ============================================================
# ОТКЛОНИТЬ ЗАПИСЬ (НАЧАЛО)
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("admin_reject_booking_"))
async def admin_reject_booking_start(callback: types.CallbackQuery, state: FSMContext):
    """Начинает процесс отклонения записи: просит ввести комментарий."""
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.", show_alert=True)
        return
    
    booking_id = int(callback.data.replace("admin_reject_booking_", ""))
    
    await state.update_data(reject_booking_id=booking_id)
    await state.set_state("waiting_for_reject_comment")
    
    await callback.message.edit_text(
        f"📝 **Отклонение записи #{booking_id}**\n\n"
        "Введите причину отклонения (комментарий для клиента):\n"
        "Например: «Мастер заболел, перенесите запись»\n\n"
        "Или отправьте «Отмена» чтобы отменить действие."
    )
    await callback.answer()


# ============================================================
# ОТКЛОНИТЬ ЗАПИСЬ (ПРИЁМ КОММЕНТАРИЯ)
# ============================================================

@router.message(F.text, StateFilter("waiting_for_reject_comment"))
async def admin_reject_booking_comment(message: types.Message, state: FSMContext):
    """Получает комментарий от админа и отклоняет запись."""
    if not is_admin(message.from_user.id):
        return
    
    data = await state.get_data()
    booking_id = data.get('reject_booking_id')
    
    if not booking_id:
        await message.answer("❌ Ошибка: не найдена запись для отклонения.")
        await state.clear()
        return
    
    if message.text.lower() in ["отмена", "cancel"]:
        await state.clear()
        await message.answer("✅ Действие отменено.", reply_markup=admin_menu)
        return
    
    comment = message.text.strip()
    
    if len(comment) < 3:
        await message.answer("⚠️ Комментарий слишком короткий. Напишите хотя бы 3 символа.\n\n"
                            "Введите причину отклонения или отправьте «Отмена».")
        return
    
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('SELECT user_id, username, service, date, time FROM bookings WHERE id = ?', (booking_id,))
    row = cur.fetchone()
    conn.close()
    
    if not row:
        await message.answer(f"❌ Запись #{booking_id} не найдена.")
        await state.clear()
        return
    
    user_id, username, service, date_str, time_str = row
    
    if cancel_booking(booking_id, user_id):
        await message.answer(
            f"✅ Запись #{booking_id} отклонена!\n\n"
            f"👤 Клиент: @{username or 'Не указан'}\n"
            f"📅 {date_str} в {time_str}\n"
            f"✂️ {service}\n"
            f"📝 Причина: {comment}\n\n"
            f"Слот {time_str} снова свободен."
        )
        
        try:
            await message.bot.send_message(
                user_id,
                f"⚠️ **Ваша запись была отклонена администратором.**\n\n"
                f"✂️ Услуга: {service}\n"
                f"📅 Дата: {date_str}\n"
                f"🕐 Время: {time_str}\n\n"
                f"📝 **Причина отклонения:**\n{comment}\n\n"
                f"Пожалуйста, запишитесь на другое время."
            )
        except Exception as e:
            logger.warning(f"Не удалось уведомить клиента {user_id}: {e}")
            await message.answer("⚠️ Не удалось отправить уведомление клиенту.")
        
        await state.clear()
        await cmd_all_bookings(message)
    else:
        await message.answer(f"❌ Не удалось отклонить запись #{booking_id}.")
        await state.clear()


# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ДЛЯ СЛОТОВ
# ============================================================

def get_admin_slots_date_kb() -> InlineKeyboardMarkup:
    buttons = []
    for i in range(14):
        d = datetime.now() + timedelta(days=i)
        label = d.strftime("%d.%m (%a)")
        buttons.append([InlineKeyboardButton(
            text=label,
            callback_data=f"admin_slots_{i}"
        )])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ============================================================
# ВСПОМОГАТЕЛЬНАЯ ФУНКЦИЯ: ВОЗВРАТ К СЛОТАМ НА ДЕНЬ
# ============================================================

async def return_to_slots_day(callback: types.CallbackQuery, date_str: str):
    """Возвращает админа к списку слотов на указанную дату."""
    try:
        dt = datetime.strptime(date_str, "%d.%m.%Y")
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        day_offset = (dt - today).days
        
        logger.info(f"Возврат к слотам: дата={date_str}, offset={day_offset}")
        
        if 0 <= day_offset < 14:
            new_callback = callback
            new_callback.data = f"admin_slots_{day_offset}"
            await admin_show_slots(new_callback)
            return
        else:
            logger.warning(f"День вне диапазона: {day_offset}")
    except Exception as e:
        logger.error(f"Ошибка при возврате к слотам: {e}")
    
    await admin_slots_menu_callback(callback)


# ============================================================
# CALLBACK-ХЕНДЛЕРЫ ДЛЯ СЛОТОВ
# ============================================================

@router.callback_query(lambda c: c.data == "admin_slots_menu")
async def admin_slots_menu_callback(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.", show_alert=True)
        return
    
    pending_dates = SlotService.get_pending_dates()
    
    text = "🕐 **Управление слотами**\n\n"
    
    if pending_dates:
        text += f"⏳ **Ожидают подтверждения:** {len(pending_dates)} дней\n"
        text += f"📅 {', '.join(pending_dates[:5])}\n"
        if len(pending_dates) > 5:
            text += f"   и ещё {len(pending_dates) - 5} дней\n"
        text += "\nВыберите дату для просмотра и редактирования:\n"
    else:
        text += "✅ Все слоты подтверждены.\n"
        text += "Новые слоты появятся через 14 дней.\n\n"
        text += "Выберите дату для просмотра:\n"
    
    await callback.message.edit_text(
        text,
        reply_markup=get_admin_slots_date_kb()
    )
    await callback.answer()


# ============================================================
# ОСНОВНОЙ ХЕНДЛЕР: ПОКАЗ СЛОТОВ
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("admin_slots_") and not c.data.startswith("admin_slots_menu"))
async def admin_show_slots(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.", show_alert=True)
        return
    
    day_offset = int(callback.data.replace("admin_slots_", ""))
    date_str = (datetime.now() + timedelta(days=day_offset)).strftime("%d.%m.%Y")
    
    slots = get_all_slots_for_date(date_str)
    
    if not slots:
        await callback.message.edit_text(
            f"📅 **{date_str}**\n\nНет слотов на эту дату.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="🔙 Назад", callback_data="admin_slots_menu")]
                ]
            )
        )
        await callback.answer()
        return
    
    has_pending = any(not slot['is_confirmed'] for slot in slots)
    
    text = f"📅 **{date_str}**\n\n"
    text += "🟢 — свободно | 🔴 — занято | ⚪ — отключено | ⏳ — ожидает\n\n"
    
    buttons = []
    
    for slot in slots:
        time = slot['time']
        
        if not slot['is_confirmed']:
            buttons.append([
                InlineKeyboardButton(
                    text=f"⏳ {time}",
                    callback_data="ignore"
                ),
                InlineKeyboardButton(
                    text="✅ Подтвердить",
                    callback_data=f"confirm_slot_{date_str}_{time}"
                ),
                InlineKeyboardButton(
                    text="❌ Отклонить",
                    callback_data=f"reject_slot_{date_str}_{time}"
                )
            ])
            
        elif slot['is_confirmed']:
            if slot['is_active']:
                booking = has_booking_on_slot(date_str, time)
                if booking:
                    buttons.append([
                        InlineKeyboardButton(
                            text=f"🔴 {time} — @{booking['username']}",
                            callback_data="ignore"
                        ),
                        InlineKeyboardButton(
                            text="❌ Отменить запись",
                            callback_data=f"slot_info_{date_str}_{time}"
                        )
                    ])
                else:
                    buttons.append([
                        InlineKeyboardButton(
                            text=f"🟢 {time}",
                            callback_data="ignore"
                        ),
                        InlineKeyboardButton(
                            text="❌ Отключить",
                            callback_data=f"slot_toggle_{date_str}_{time}"
                        )
                    ])
            else:
                buttons.append([
                    InlineKeyboardButton(
                        text=f"⚪ {time}",
                        callback_data="ignore"
                    ),
                    InlineKeyboardButton(
                        text="✅ Включить",
                        callback_data=f"slot_toggle_{date_str}_{time}"
                    )
                ])
    
    if has_pending:
        buttons.append([InlineKeyboardButton(
            text=f"✅ Подтвердить все слоты на {date_str}",
            callback_data=f"confirm_day_{date_str}"
        )])
    
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="admin_slots_menu")])
    
    await callback.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )
    await callback.answer()


# ============================================================
# ПОДТВЕРДИТЬ ВСЕ СЛОТЫ НА ДЕНЬ
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("confirm_day_"))
async def admin_confirm_day_slots(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.", show_alert=True)
        return
    
    date_str = callback.data.replace("confirm_day_", "")
    
    conn = get_connection()
    cur = conn.cursor()
    now_iso = datetime.now().isoformat()
    
    cur.execute('''
        UPDATE slots 
        SET is_confirmed = 1, updated_at = ?
        WHERE date = ? AND is_confirmed = 0
    ''', (now_iso, date_str))
    
    confirmed = cur.rowcount
    
    cur.execute('''
        UPDATE slot_batches 
        SET status = 'confirmed', confirmed_at = ?
        WHERE status = 'pending'
    ''', (now_iso,))
    
    conn.commit()
    conn.close()
    
    logger.info(f"✅ Подтверждено {confirmed} слотов на {date_str}")
    
    await callback.answer(f"✅ Подтверждено {confirmed} слотов на {date_str}!")
    await return_to_slots_day(callback, date_str)


# ============================================================
# ПОДТВЕРДИТЬ ОТДЕЛЬНЫЙ СЛОТ
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("confirm_slot_"))
async def admin_confirm_single_slot(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.", show_alert=True)
        return
    
    raw = callback.data.replace("confirm_slot_", "")
    parts = raw.rsplit("_", 1)
    
    if len(parts) != 2:
        await callback.answer("❌ Неверный формат данных.", show_alert=True)
        return
    
    date_str = parts[0]
    time_str = parts[1]
    
    conn = get_connection()
    cur = conn.cursor()
    now_iso = datetime.now().isoformat()
    
    cur.execute('''
        UPDATE slots 
        SET is_confirmed = 1, updated_at = ?
        WHERE date = ? AND time = ? AND is_confirmed = 0
    ''', (now_iso, date_str, time_str))
    
    confirmed = cur.rowcount
    conn.commit()
    conn.close()
    
    if confirmed:
        await callback.answer(f"✅ Слот {time_str} подтверждён!")
    else:
        await callback.answer("⚠️ Слот уже подтверждён или не найден.", show_alert=True)
    
    await return_to_slots_day(callback, date_str)


# ============================================================
# ОТКЛОНИТЬ ОТДЕЛЬНЫЙ СЛОТ
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("reject_slot_"))
async def admin_reject_single_slot(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.", show_alert=True)
        return
    
    raw = callback.data.replace("reject_slot_", "")
    parts = raw.rsplit("_", 1)
    
    if len(parts) != 2:
        await callback.answer("❌ Неверный формат данных.", show_alert=True)
        return
    
    date_str = parts[0]
    time_str = parts[1]
    
    toggle_slot_status(date_str, time_str, 'is_active', 0)
    
    conn = get_connection()
    cur = conn.cursor()
    now_iso = datetime.now().isoformat()
    cur.execute('''
        UPDATE slots 
        SET is_confirmed = 1, updated_at = ?
        WHERE date = ? AND time = ? AND is_confirmed = 0
    ''', (now_iso, date_str, time_str))
    conn.commit()
    conn.close()
    
    await callback.answer(f"❌ Слот {time_str} отклонён!")
    await return_to_slots_day(callback, date_str)


# ============================================================
# ВКЛЮЧИТЬ/ОТКЛЮЧИТЬ СЛОТ
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("slot_toggle_"))
async def admin_toggle_slot(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.", show_alert=True)
        return
    
    raw = callback.data.replace("slot_toggle_", "")
    parts = raw.rsplit("_", 1)
    
    if len(parts) != 2:
        await callback.answer("❌ Неверный формат данных.", show_alert=True)
        logger.error(f"Неверный формат callback: {callback.data}")
        return
    
    date_str = parts[0]
    time_str = parts[1]
    
    booking = has_booking_on_slot(date_str, time_str)
    
    if booking:
        await callback.answer(
            f"⚠️ Невозможно отключить слот {time_str}\n"
            f"На этот слот уже записан клиент @{booking['username']}",
            show_alert=True
        )
        return
    
    slots = get_all_slots_for_date(date_str)
    for slot in slots:
        if slot['time'] == time_str:
            new_status = 0 if slot['is_active'] else 1
            toggle_slot_status(date_str, time_str, 'is_active', new_status)
            break
    
    await callback.answer("✅ Статус слота обновлён!")
    await return_to_slots_day(callback, date_str)


# ============================================================
# ИНФОРМАЦИЯ О ЗАПИСИ
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("slot_info_"))
async def admin_slot_info(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.", show_alert=True)
        return
    
    parts = callback.data.replace("slot_info_", "").split("_")
    
    if len(parts) < 5:
        await callback.answer("❌ Неверный формат данных.", show_alert=True)
        return
    
    date_str = f"{parts[0]}_{parts[1]}_{parts[2]}"
    time_str = f"{parts[3]}:{parts[4]}"
    
    booking = has_booking_on_slot(date_str, time_str)
    
    if not booking:
        await callback.answer("Запись уже отменена.", show_alert=True)
        await admin_show_slots(callback)
        return
    
    await callback.message.edit_text(
        f"📋 **Информация о записи**\n\n"
        f"🆔 #{booking['id']}\n"
        f"📅 {date_str} в {time_str}\n"
        f"✂️ {booking['service']}\n"
        f"👤 Клиент: @{booking['username']}\n"
        f"📞 Телефон: {booking['phone']}\n\n"
        f"Что хотите сделать?",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(
                    text="❌ Отменить запись клиента",
                    callback_data=f"admin_cancel_booking_{booking['id']}"
                )],
                [InlineKeyboardButton(
                    text="🔙 Назад к слотам",
                    callback_data=f"admin_slots_back_{date_str}"
                )]
            ]
        )
    )
    await callback.answer()


# ============================================================
# ОТМЕНИТЬ ЗАПИСЬ КЛИЕНТА
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("admin_cancel_booking_"))
async def admin_cancel_booking_by_id(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.", show_alert=True)
        return
    
    booking_id = int(callback.data.replace("admin_cancel_booking_", ""))
    
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('SELECT user_id, username, service, date, time FROM bookings WHERE id = ?', (booking_id,))
    row = cur.fetchone()
    conn.close()
    
    if not row:
        await callback.answer("Запись не найдена.", show_alert=True)
        return
    
    user_id, username, service, date_str, time_str = row
    
    if cancel_booking(booking_id, user_id):
        await callback.message.edit_text(
            f"✅ Запись #{booking_id} отменена!\n\n"
            f"👤 Клиент: @{username or 'Не указан'}\n"
            f"📅 {date_str} в {time_str}\n"
            f"✂️ {service}\n\n"
            f"Слот {time_str} снова свободен."
        )
        
        try:
            await callback.bot.send_message(
                user_id,
                f"⚠️ Ваша запись #{booking_id} была отменена администратором.\n\n"
                f"✂️ {service}\n"
                f"📅 {date_str} в {time_str}\n\n"
                f"Приносим извинения за неудобства."
            )
        except Exception as e:
            logger.warning(f"Не удалось уведомить клиента {user_id}: {e}")
        
        await callback.answer("✅ Запись отменена!")
    else:
        await callback.answer("❌ Не удалось отменить запись.", show_alert=True)


# ============================================================
# ВОЗВРАТ К СЛОТАМ ПОСЛЕ ИНФОРМАЦИИ
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("admin_slots_back_"))
async def admin_back_to_slots_from_info(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.", show_alert=True)
        return
    
    date_str = callback.data.replace("admin_slots_back_", "")
    await return_to_slots_day(callback, date_str)


# ============================================================
# ИНФОРМАЦИЯ О НЕПОДТВЕРЖДЁННОМ СЛОТЕ
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("slot_pending_"))
async def admin_slot_pending_info(callback: types.CallbackQuery):
    await callback.answer(
        "⏳ Этот слот ещё не подтвержден.\n"
        "Нажмите «Подтвердить» или «Отклонить».",
        show_alert=True
    )


# ============================================================
# ПОДТВЕРДИТЬ ВСЕ СЛОТЫ (ИЗ УВЕДОМЛЕНИЯ)
# ============================================================

@router.callback_query(lambda c: c.data and c.data.startswith("confirm_all_slots_"))
async def admin_confirm_all_slots(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.", show_alert=True)
        return
    
    batch_id = int(callback.data.replace("confirm_all_slots_", ""))
    
    result = SlotService.confirm_slots(batch_id)
    
    await callback.message.edit_text(
        f"✅ **Все слоты подтверждены!**\n\n"
        f"📊 Доступно для записи: {result['confirmed_slots']} слотов\n"
        f"🚫 Отключено: {result['disabled_slots']} слотов\n"
        f"📌 Всего: {result['total_slots']} слотов\n\n"
        f"Клиенты теперь могут записываться на эти слоты."
    )
    await callback.answer("✅ Слоты подтверждены!")