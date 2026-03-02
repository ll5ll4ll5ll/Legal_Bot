import asyncio
import logging
from typing import Dict, Optional

from openai import AsyncOpenAI

from config import load_config
from services.sheets import SheetsManager

config = load_config()
client = AsyncOpenAI(api_key=config["OPENAI_API_KEY"])

# Глобальный экземпляр sheets_manager для использования в AssistantManager
sheets_manager = SheetsManager(
    log_sheet_id=config["SHEETS_LOG_SHEET_ID"],
    faq_sheet_id=config["SHEETS_FQA_SHEET_ID"],
    bookings_sheet_id=config["SHEETS_BOOKINGS_SHEET_ID"]
)

# Глобальный экземпляр assistant_manager для использования в хендлерах
assistant_manager = None


class AssistantManager:
    """
    Менеджер для работы с OpenAI Assistant API.

    Поддерживает создание/получение Thread для каждого пользователя,
    отправку сообщений и получение ответов с использованием RAG (file_search).
    Управляет процессом записи на консультацию через функции ассистента.
    """

    def __init__(self, assistant_id: str):
        """
        Инициализация менеджера ассистента.

        Args:
            assistant_id (str): ID ассистента в OpenAI.
        """
        self.assistant_id = assistant_id
        self.threads: Dict[int, str] = {}  # user_id -> thread_id
        self.booking_mode: Dict[int, bool] = {}  # user_id -> booking_mode status
        self.logger = logging.getLogger(__name__)

    def reset_user_state(self, user_id: int) -> None:
        """
        Сбрасывает состояние пользователя.

        Args:
            user_id (int): Telegram user_id.
        """
        # Сбрасываем режим записи
        if user_id in self.booking_mode:
            self.booking_mode[user_id] = False
        # Сбрасываем thread_id для начала нового диалога с ассистентом
        if user_id in self.threads:
            del self.threads[user_id]
        self.logger.info(f"Состояние пользователя {user_id} сброшено, начат новый диалог")

    async def get_thread_id(self, user_id: int) -> str:
        """
        Получает или создает thread_id для пользователя.

        Args:
            user_id (int): Telegram user_id.

        Returns:
            str: Идентификатор Thread.
        """
        if user_id not in self.threads:
            thread = await client.beta.threads.create()
            self.threads[user_id] = thread.id
            self.logger.info(f"Создан новый thread для user_id={user_id}: {thread.id}")
        return self.threads[user_id]

    async def add_message(self, user_id: int, content: str) -> None:
        """
        Добавляет сообщение пользователя в thread.

        Args:
            user_id (int): Telegram user_id.
            content (str): Текст сообщения.
        """
        thread_id = await self.get_thread_id(user_id)
        try:
            await client.beta.threads.messages.create(
                thread_id=thread_id,
                role="user",
                content=content
            )
            self.logger.info(f"Сообщение добавлено в thread {thread_id} от user_id={user_id}")
        except Exception as e:
            self.logger.error(f"Ошибка при добавлении сообщения в thread {thread_id}: {e}")
            raise

    async def get_response(self, user_id: int) -> str:
        """
        Запускает run и возвращает ответ ассистента.

        Args:
            user_id (int): Telegram user_id.

        Returns:
            str: Ответ ассистента.
        """
        # Устанавливаем режим записи в зависимости от того, был ли вызван get_system_time
        if user_id not in self.booking_mode:
            self.booking_mode[user_id] = False
            
        thread_id = await self.get_thread_id(user_id)

        try:
            # Получаем текущее системное время
            import datetime
            system_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # Создаем инструменты для работы с записью
            tools = [
                {
                    "type": "function",
                    "function": {
                        "name": "get_system_time",
                        "description": "Возвращает текущую дату и время сервера для точных расчетов",
                        "parameters": {
                            "type": "object",
                            "properties": {},
                            "required": []
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "save_booking_data",
                        "description": "Сохраняет данные записи клиента в Google Sheets",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "name": {
                                    "type": "string",
                                    "description": "Имя клиента"
                                },
                                "phone": {
                                    "type": "string",
                                    "description": "Номер телефона клиента"
                                },
                                "datetime": {
                                    "type": "string",
                                    "description": "Дата и время записи"
                                },
                                "comments": {
                                    "type": "string",
                                    "description": "Дополнительные комментарии клиента"
                                }
                            },
                            "required": ["name", "phone", "datetime"]
                        }
                    }
                }
            ]
            
            # Запуск run с инструментами
            run = await client.beta.threads.runs.create(
                thread_id=thread_id,
                assistant_id=self.assistant_id,
                tools=tools
            )

            # Ожидание завершения run
            while run.status in ["queued", "in_progress", "cancelling"]:
                await asyncio.sleep(1)
                run = await client.beta.threads.runs.retrieve(
                    thread_id=thread_id,
                    run_id=run.id
                )

            if run.status == "completed":
                # Получение последнего сообщения
                messages = await client.beta.threads.messages.list(thread_id=thread_id, limit=1)
                if messages.data:
                    return messages.data[0].content[0].text.value
                else:
                    return "Ассистент не смог сформировать ответ. Попробуйте уточнить вопрос."
            elif run.status == "requires_action":
                # Обработка требуемого действия
                self.logger.info(f"Требуется действие для run {run.id} в thread {thread_id}")
                
                # Подготавливаем ответ с вызовом функций
                tool_calls = []
                action_completed = False
                
                for tool in run.required_action.submit_tool_outputs.tool_calls:
                    if tool.function.name == "get_system_time":
                        tool_calls.append({
                            "tool_call_id": tool.id,
                            "output": system_time
                        })
                        # Включаем режим записи при вызове функции get_system_time
                        self.booking_mode[user_id] = True
                        self.logger.info(f"Режим записи включен для user_id={user_id} после вызова get_system_time")
                    
                    elif tool.function.name == "save_booking_data":
                        # Извлекаем параметры из вызова функции
                        function_args = eval(tool.function.arguments)
                        name = function_args["name"]
                        phone = function_args["phone"]
                        datetime = function_args["datetime"]
                        comments = function_args.get("comments", "")
                        
                        # Сохраняем данные записи
                        await sheets_manager.save_booking_data(name, phone, datetime, comments, user_id)
                        
                        # Отправляем успешный результат
                        tool_calls.append({
                            "tool_call_id": tool.id,
                            "output": "Данные записи успешно сохранены"
                        })
                        
                        # Отключаем режим записи после сохранения данных
                        self.booking_mode[user_id] = False
                        self.logger.info(f"Режим записи отключен для user_id={user_id} после сохранения данных")
                        action_completed = True
                
                # Отправляем результат функции обратно в ассистент
                if tool_calls:
                    run = await client.beta.threads.runs.submit_tool_outputs(
                        thread_id=thread_id,
                        run_id=run.id,
                        tool_outputs=tool_calls
                    )
                    
                    # Продолжаем ожидание завершения run
                    while run.status in ["queued", "in_progress", "cancelling", "requires_action"]:
                        await asyncio.sleep(1)
                        run = await client.beta.threads.runs.retrieve(
                            thread_id=thread_id,
                            run_id=run.id
                        )
                        
                        # Дополнительная обработка, если требуется новое действие
                        if run.status == "requires_action":
                            # Проверяем, нужно ли вызвать get_system_time снова
                            tool_calls = []
                            for tool in run.required_action.submit_tool_outputs.tool_calls:
                                if tool.function.name == "get_system_time":
                                    tool_calls.append({
                                        "tool_call_id": tool.id,
                                        "output": system_time
                                    })
                                    
                            if tool_calls:
                                run = await client.beta.threads.runs.submit_tool_outputs(
                                    thread_id=thread_id,
                                    run_id=run.id,
                                    tool_outputs=tool_calls
                                )
                                
                                # После отправки инструментов продолжаем ожидание
                                continue
                    
                    # Возвращаем финальный ответ
                if run.status == "completed":
                    messages = await client.beta.threads.messages.list(thread_id=thread_id, limit=1)
                    if messages.data and messages.data[0].content:
                        content_value = messages.data[0].content[0].text.value
                        if content_value and content_value.strip():
                            return content_value
                        else:
                            return "Извините, не удалось получить содержательный ответ. Попробуйте переформулировать вопрос."
                    else:
                        return "Ассистент не смог сформировать ответ. Попробуйте уточнить вопрос."
                # Статус requires_action обрабатывается в основном цикле
                elif run.status == "failed":
                    self.logger.error(f"Run завершился с ошибкой: {run.status}")
                    return "Произошла ошибка при обработке запроса. Попробуйте позже."
                elif run.status == "expired":
                    self.logger.error(f"Run истек: {run.status}")
                    return "Время обработки запроса истекло. Попробуйте позже."
                elif run.status == "cancelled":
                    self.logger.error(f"Run отменен: {run.status}")
                    return "Обработка запроса была отменена."
            else:
                self.logger.error(f"Run завершился с ошибкой: {run.status}")
                return "Произошла ошибка при обработке запроса. Попробуйте позже."

        except Exception as e:
            self.logger.error(f"Ошибка при получении ответа от ассистента: {e}")
            raise
