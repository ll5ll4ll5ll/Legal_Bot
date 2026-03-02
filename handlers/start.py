from aiogram import Router, types
from aiogram.filters import Command
import logging

from utils.keyboards import get_start_keyboard
from .ask import handle_question
from main import assistant_manager

router = Router()
logger = logging.getLogger(__name__)

@router.message(Command("start"))
async def cmd_start(message: types.Message):
    # Сбрасываем состояние пользователя
    assistant_manager.reset_user_state(message.from_user.id)
    # Логируем сброс состояния для отладки
    logger = logging.getLogger(__name__)
    logger.info(f"Состояние пользователя {message.from_user.id} сброшено при команде /start")
    """
    Обработчик команды /start.

    Args:
        message (types.Message): Входящее сообщение.
    """
    await message.answer(
        "Добро пожаловать в юридический консультационный бот!\n"
        "Я помогу вам с вопросами по российскому законодательству.\n\n"
        "Выберите действие:",
        parse_mode="HTML",
        reply_markup=get_start_keyboard()
    )


@router.callback_query(lambda c: c.data == "ask_question")
async def ask_question_callback(callback: types.CallbackQuery):
    await callback.message.answer("Введите ваш вопрос:")
    await callback.answer()


@router.callback_query(lambda c: c.data == "help")
async def help_callback(callback: types.CallbackQuery):
    await callback.message.answer(
        "Я являюсь юридическим ассистентом, который поможет вам с вопросами в области гражданского права Российской Федерации. Вот некоторые аспекты, по которым вы можете задать вопросы:\n\n"
        "1. Недвижимость: покупка, продажа, аренда, ипотечное кредитование.\n"
        "2. Корпоративное право: регистрация и ликвидация компаний, акционерные и договорные отношения.\n"
        "3. Гражданское право: обязательства, ответственность, защита прав.\n\n"
        "Если у вас есть конкретный вопрос, пожалуйста, задайте его!\n\n"
        "/start — начать диалог\n"
        "/help — помощь\n"
        "/ask — задать вопрос юристу\n"
        "/booking — записаться на консультацию"
    )
    await callback.answer()


@router.callback_query(lambda c: c.data == "about")
async def about_callback(callback: types.CallbackQuery):
    await callback.message.answer(
        "Этот бот использует ИИ для предоставления юридических консультаций\n"
        "на основе действующего законодательства РФ.\n\n"
        "Разработан с использованием OpenAI Assistant API и Google Sheets."
    )
    await callback.answer()


@router.callback_query(lambda c: c.data == "booking")
async def booking_callback(callback: types.CallbackQuery):
    # Создаем новое сообщение с текстом "запись" для передачи в ассистент
    from aiogram.types import Message
    from aiogram.utils.chat_action import ChatActionSender
    
    # Создаем словарь с данными сообщения
    new_message_data = {
        "message_id": callback.message.message_id,
        "from_user": callback.from_user.model_dump(),
        "chat": callback.message.chat.model_dump(),
        "date": callback.message.date,
        "text": "запись"
    }
    
    # Создаем Message объект из словаря
    from aiogram.types import Message
    new_message = Message.model_validate(new_message_data)
    
    # Устанавливаем бота для метода
    new_message = new_message.as_(callback.bot)
    
    # Отправляем действие "печатает" для визуального подтверждения
    async with ChatActionSender.typing(callback.message.chat.id, callback.bot):
        await handle_question(new_message)
    
    try:
        await callback.answer()
    except Exception as e:
        # Игнорируем ошибку, если callback query устарел
        pass
