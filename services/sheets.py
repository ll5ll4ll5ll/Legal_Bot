import gspread_asyncio
import asyncio
from typing import List, Optional
from datetime import datetime
import logging

from config import load_config

class AsyncioGspreadClientManager(gspread_asyncio.AsyncioGspreadClientManager):
    """
    Менеджер асинхронного клиента Google Sheets.
    """

    def __init__(self):
        super().__init__(self.get_creds)

    def get_creds(self):
        from google.oauth2.service_account import Credentials
        scopes = [
            'https://www.googleapis.com/auth/spreadsheets',
            'https://www.googleapis.com/auth/drive'
        ]
        try:
            return Credentials.from_service_account_file('credentials.json', scopes=scopes)
        except Exception as e:
            raise ValueError(f"Ошибка при загрузке credentials.json: {e}")


class SheetsManager:
    """
    Менеджер для работы с Google Sheets.

    Поддерживает запись логов, поиск по FAQ и сохранение данных записи.
    """

    def __init__(self, log_sheet_id: str, faq_sheet_id: str, bookings_sheet_id: str):
        """
        Инициализация менеджера таблиц.

        Args:
            log_sheet_id (str): ID таблицы для логирования.
            faq_sheet_id (str): ID таблицы с FAQ.
            bookings_sheet_id (str): ID таблицы для записи клиентов.
        """
        self.agcm = AsyncioGspreadClientManager()
        self.log_sheet_id = log_sheet_id
        self.faq_sheet_id = faq_sheet_id
        self.bookings_sheet_id = bookings_sheet_id
        self.logger = logging.getLogger(__name__)

    async def log_query(self, user_id: int, question: str, answer: str) -> None:
        """
        Записывает лог запроса в Google Sheets.

        Args:
            user_id (int): Telegram user_id.
            question (str): Вопрос пользователя.
            answer (str): Ответ бота.
        """
        try:
            client = await self.agcm.authorize()
            sheet = await client.open_by_key(self.log_sheet_id)
            worksheet = await sheet.get_worksheet(0)  # Первый лист

            row = [
                str(user_id),
                question,
                answer,
                datetime.now().isoformat()
            ]
            await worksheet.append_row(row)

            self.logger.info(f"Запрос user_id={user_id} записан в лог-таблицу")
        except Exception as e:
            self.logger.error(f"Ошибка при записи в Google Sheets: {e}")
            raise

    async def search_faq(self, query: str) -> Optional[str]:
        """Ищет ответ в FAQ по ключевым словам.

        Args:
            query (str): Вопрос пользователя.

        Returns:
            Optional[str]: Найденный ответ или None.
        """
        if not query:
            return None

        try:
            client = await self.agcm.authorize()
            sheet = await client.open_by_key(self.faq_sheet_id)
            worksheet = await sheet.get_worksheet(0)
            data = await worksheet.get_all_records()

            # Простой поиск по ключевым словам в вопросах FAQ
            query_lower = query.lower()
            for row in data:
                faq_question = str(row.get("question", "")).lower()
                if query_lower in faq_question:
                    return str(row.get("answer", ""))

            return None
        except Exception as e:
            self.logger.error(f"Ошибка при поиске в FAQ: {e}")
            raise

    async def save_booking_data(self, name: str, phone: str, booking_datetime: str, comments: str = "", user_id: int = None) -> None:
        """Сохраняет данные записи клиента в Google Sheets.

        Args:
            name (str): Имя клиента
            phone (str): Номер телефона клиента
            booking_datetime (str): Дата и время записи
            comments (str): Дополнительные комментарии клиента
        """
        try:
            client = await self.agcm.authorize()
            sheet = await client.open_by_key(self.bookings_sheet_id)
            worksheet = await sheet.get_worksheet(0)  # Первый лист

            row = [
                name,
                phone,
                booking_datetime,
                comments,
                datetime.now().isoformat(),
                user_id
            ]
            await worksheet.append_row(row)

            self.logger.info(f"Данные записи сохранены в таблицу: {name}, {phone}, {booking_datetime}")
        except Exception as e:
            self.logger.error(f"Ошибка при сохранении данных записи в Google Sheets: {e}")
            raise