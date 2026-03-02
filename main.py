import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.enums.parse_mode import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties

from config import load_config
from handlers import start, ask, help
from services.assistant import AssistantManager
from config import load_config

# Загружаем конфигурацию
config = load_config()

# Инициализация глобального экземпляра assistant_manager после загрузки конфигурации
assistant_manager = AssistantManager(config["ASSISTANT_ID"])

# Экспортируем assistant_manager для использования в других модулях
__all__ = ['assistant_manager']

# Экспортируем config для использования в других модулях
__all__.append('config')


class LoggingMiddleware:
    """
    Middleware для логирования входящих запросов.
    """

    async def __call__(self, handler, event, data):
        user_id = event.from_user.id
        message_text = event.text or "(не текст)"
        logging.info(f"Получено сообщение от user_id={user_id}: {message_text}")
        return await handler(event, data)


def setup_handlers(dp: Dispatcher) -> None:
    """
    Регистрирует все обработчики в диспетчере.

    Args:
        dp (Dispatcher): Диспетчер aiogram.
    """
    dp.include_router(start.router)
    dp.include_router(ask.router)
    dp.include_router(help.router)


def setup_middlewares(dp: Dispatcher) -> None:
    """
    Настраивает middleware.

    Args:
        dp (Dispatcher): Диспетчер aiogram.
    """
    dp.message.outer_middleware(LoggingMiddleware())


async def main() -> None:
    """
    Точка входа в приложение.
    """
    config = load_config()

    # Настройка логирования
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    logger = logging.getLogger(__name__)

    # Инициализация бота и диспетчера
    bot = Bot(token=config["TELEGRAM_BOT_TOKEN"], default=DefaultBotProperties(parse_mode=None))
    dp = Dispatcher(storage=MemoryStorage())

    # Настройка обработчиков и middleware
    setup_handlers(dp)
    setup_middlewares(dp)

    logger.info("Бот запущен и готов к работе")

    # Запуск бота
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Бот остановлен вручную")
