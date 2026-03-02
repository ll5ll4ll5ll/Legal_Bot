from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def get_start_keyboard() -> InlineKeyboardMarkup:
    """
    Возвращает inline-клавиатуру для команды /start.

    Returns:
        InlineKeyboardMarkup: Клавиатура с кнопками.
    """
    keyboard = [
        [
            InlineKeyboardButton(text="Задать вопрос", callback_data="ask_question"),
            InlineKeyboardButton(text="Помощь", callback_data="help"),
        ],
        [
            InlineKeyboardButton(text="Запись на консультацию", callback_data="booking")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)
