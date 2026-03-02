from aiogram import Router, types, F
from services.assistant import AssistantManager
from services.sheets import SheetsManager
from utils.formatters import format_legal_response
from config import load_config
import logging

# Импортируем глобальный экземпляр assistant_manager из main
from main import assistant_manager

config = load_config()

# Глобальный экземпляр assistant_manager для доступа к состоянию режима записи
# Убираем двойную инициализацию, используем экземпляр из main.py
router = Router()

# Инициализация сервисов
sheets_manager = SheetsManager(
    log_sheet_id=config["SHEETS_LOG_SHEET_ID"],
    faq_sheet_id=config["SHEETS_FQA_SHEET_ID"],
    bookings_sheet_id=config["SHEETS_BOOKINGS_SHEET_ID"]
)


@router.message(F.text)
async def handle_question(message: types.Message):
    # Проверка на команду /booking или /ask без текста
    if message.text.strip() == "/booking":
        # Имитируем ввод пользователем команды '/ask запись'
        message.text = "/ask запись"
    elif message.text.strip() == "/ask":
        await message.answer("Введите ваш вопрос:")
        return
    
    # Проверка на команду /ask без текста
    if message.text.strip() == "/ask":
        await message.answer("Введите ваш вопрос:")
        return
        
    # Проверка на команду /help
    if message.text.strip() == "/help":
        await message.answer(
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
        return

    user_id = message.from_user.id
    question = message.text

    try:
        logging.info(f"Обработка запроса от user_id={user_id}: {question}")
        
        # Проверяем, находится ли пользователь в режиме записи (вызван get_system_time)
        # Убедимся, что assistant_manager инициализирован
        if assistant_manager is None:
            raise ValueError("assistant_manager не инициализирован")
            
        in_booking_mode = assistant_manager.booking_mode.get(user_id, False)
        
        if in_booking_mode:
            logging.info(f"Пользователь user_id={user_id} находится в режиме записи, пропускаем FAQ")
        else:
            # Только если не в режиме записи - ищем в FAQ
            faq_answer = await sheets_manager.search_faq(question)
            if faq_answer:
                logging.info(f"Найден ответ в FAQ для user_id={user_id}")
                await message.answer(faq_answer, parse_mode="HTML")
                await sheets_manager.log_query(user_id, question, faq_answer)
                return
            
        # Проверяем, сброшен ли режим записи после /start
        if message.text.strip() == "/start" and in_booking_mode:
            logging.info(f"Режим записи сброшен после команды /start для user_id={user_id}")

        # Если нет в FAQ — обращаемся к ИИ
        await assistant_manager.add_message(user_id, question)
        raw_response = await assistant_manager.get_response(user_id)
        
        formatted_response = format_legal_response(raw_response)
        await message.answer(formatted_response, parse_mode="HTML")
        
        await sheets_manager.log_query(user_id, question, raw_response)

    except Exception as e:
        # Используем bot.send_message вместо message.answer
        await message.bot.send_message(
            chat_id=message.chat.id,
            text=f"Произошла ошибка при обработке запроса: {e}"
        )
        