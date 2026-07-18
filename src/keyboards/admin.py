from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

# ===== Главное меню для АДМИНА =====
admin_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📊 Все записи")],
        [KeyboardButton(text="📅 Сегодняшние записи")],
        [KeyboardButton(text="📈 Статистика")],
        [KeyboardButton(text="🕐 Управление слотами")],
        [KeyboardButton(text="🔙 В клиентское меню")]  # Оставляем
    ],
    resize_keyboard=True
)


def get_slots_confirmation_kb(batch_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text="🕐 Управление слотами",
                callback_data="admin_slots_menu"
            )],
            [InlineKeyboardButton(
                text="✅ Подтвердить все слоты",
                callback_data=f"confirm_all_slots_{batch_id}"
            )]
        ]
    )