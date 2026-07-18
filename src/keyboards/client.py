from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from datetime import datetime, timedelta

from src.database.queries import get_available_slots

# ===== Клиентское меню (обычное) =====
client_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="✂️ Записаться")],
        [KeyboardButton(text="📋 Мои записи")],
        [KeyboardButton(text="❓ О нас"), KeyboardButton(text="📞 Контакты")]
    ],
    resize_keyboard=True
)


# ===== Клиентское меню для АДМИНА (с кнопкой возврата) =====
admin_client_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="✂️ Записаться")],
        [KeyboardButton(text="📋 Мои записи")],
        [KeyboardButton(text="❓ О нас"), KeyboardButton(text="📞 Контакты")],
        [KeyboardButton(text="🔙 В админ-панель")]  # <-- Новая кнопка!
    ],
    resize_keyboard=True
)

# ===== Главное меню для КЛИЕНТА =====
client_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="✂️ Записаться")],
        [KeyboardButton(text="📋 Мои записи")],
        [KeyboardButton(text="❓ О нас"), KeyboardButton(text="📞 Контакты")]
    ],
    resize_keyboard=True
)


# ===== Выбор услуги =====
services_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="💇 Мужская стрижка", callback_data="service_men")],
        [InlineKeyboardButton(text="💆 Женская стрижка", callback_data="service_women")],
        [InlineKeyboardButton(text="🎨 Окрашивание", callback_data="service_color")],
        [InlineKeyboardButton(text="🌿 Уход за волосами", callback_data="service_care")],
        [InlineKeyboardButton(text="📋 Другое", callback_data="service_other")]
    ]
)


# ===== Выбор даты (следующие 5 дней) =====
def get_dates_kb() -> InlineKeyboardMarkup:
    """Генерирует кнопки с датами на следующие 5 дней."""
    buttons = []
    for i in range(5):
        d = datetime.now() + timedelta(days=i)
        label = d.strftime("%d.%m (%a)")
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"date_{i}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ===== Выбор времени (динамический, на основе свободных слотов) =====
def get_time_kb(date_str: str) -> InlineKeyboardMarkup:
    """Генерирует кнопки с доступным временем для указанной даты.
    
    Args:
        date_str: Дата в формате DD.MM.YYYY
    
    Returns:
        InlineKeyboardMarkup с доступными слотами
    """
    available_slots = get_available_slots(date_str)
    
    if not available_slots:
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад к выбору даты", callback_data="back_to_date")]
            ]
        )
    
    # Группируем по 2 кнопки в ряд
    buttons = []
    row = []
    for i, slot in enumerate(available_slots):
        row.append(InlineKeyboardButton(text=slot, callback_data=f"time_{slot}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_date")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ===== Подтверждение записи =====
confirm_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_yes")],
        [InlineKeyboardButton(text="❌ Отменить", callback_data="confirm_no")]
    ]
)


# ===== Кнопка "Назад" (для возврата в главное меню) =====
back_menu = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="⬅️ Назад")]],
    resize_keyboard=True
)