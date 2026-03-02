import os
from dotenv import load_dotenv


def load_config():
    """
    Загружает переменные окружения из .env файла.

    Returns:
        dict: Словарь с конфигурационными параметрами.
    """
    load_dotenv()

    config = {
        "TELEGRAM_BOT_TOKEN": os.getenv("TELEGRAM_BOT_TOKEN"),
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY"),
        "ASSISTANT_ID": os.getenv("ASSISTANT_ID"),
        "SHEETS_LOG_SHEET_ID": os.getenv("SHEETS_LOG_SHEET_ID"),
        "SHEETS_FQA_SHEET_ID": os.getenv("SHEETS_FQA_SHEET_ID"),
        "SHEETS_BOOKINGS_SHEET_ID": os.getenv("SHEETS_BOOKINGS_SHEET_ID"),
    }

    # Проверка обязательных переменных
    required_keys = [
        "TELEGRAM_BOT_TOKEN",
        "OPENAI_API_KEY",
        "ASSISTANT_ID",
        "SHEETS_LOG_SHEET_ID",
        "SHEETS_FQA_SHEET_ID",
        "SHEETS_BOOKINGS_SHEET_ID",
    ]

    for key in required_keys:
        if not config.get(key):
            raise ValueError(f"Отсутствует обязательная переменная окружения: {key}")

    return config
