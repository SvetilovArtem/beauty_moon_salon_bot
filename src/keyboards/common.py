from aiogram.types import ReplyKeyboardMarkup, KeyboardButton


# ===== Кнопка "Назад" (универсальная) =====
back_button = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="⬅️ Назад")]],
    resize_keyboard=True
)


# ===== Кнопка отмены (для прерывания сценария) =====
cancel_button = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="❌ Отмена")]],
    resize_keyboard=True
)


# ===== Меню выбора действий (для общих случаев) =====
action_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🔙 В главное меню")],
        [KeyboardButton(text="❌ Отмена")]
    ],
    resize_keyboard=True
)