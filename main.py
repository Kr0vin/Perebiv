"""
main.py — Точка входа OverbidBot.
Запускает бота с автоматическим переподключением при ошибках.
"""

import asyncio
import sys
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.exceptions import TelegramAPIError

from config import BOT_TOKEN
from database.db import init_db
from handlers import admin, common, overbid
from middleware.logging_middleware import LoggingMiddleware
from utils.logger import logger


# ── Сборка диспетчера ─────────────────────────────────────
def build_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())

    # Middleware
    dp.message.middleware(LoggingMiddleware())

    # Роутеры (порядок важен!)
    dp.include_router(common.router)   # /start, /help, /status
    dp.include_router(admin.router)    # /startshift и т.д.
    dp.include_router(overbid.router)  # Отслеживание сообщений

    return dp


# ── Главная функция ───────────────────────────────────────
async def main() -> None:
    """Инициализирует БД и запускает polling с reconnect."""
    # Инициализация базы данных
    logger.info("🗄️  Инициализация базы данных...")
    await init_db()
    logger.info("✅ База данных готова.")

    # Создание бота
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = build_dispatcher()

    # Информация о боте
    try:
        me = await bot.get_me()
        logger.info(
            f"🤖 Бот запущен: @{me.username}  │  "
            f"ID: {me.id}  │  Имя: {me.full_name}"
        )
    except TelegramAPIError as e:
        logger.error(f"❌ Не удалось получить данные бота: {e}")
        sys.exit(1)

    logger.info("🚀 Начинаю polling...")
    logger.info("─" * 60)

    # Polling с автоматическим переподключением
    retry_delay = 5  # секунд между попытками
    while True:
        try:
            await dp.start_polling(
                bot,
                allowed_updates=["message", "callback_query"],
                drop_pending_updates=True,
            )
        except TelegramAPIError as e:
            logger.error(f"❌ Ошибка Telegram API: {e}")
            logger.info(f"⏳ Переподключение через {retry_delay}с...")
            await asyncio.sleep(retry_delay)
        except (KeyboardInterrupt, SystemExit):
            logger.info("🛑 Бот остановлен вручную.")
            break
        except Exception as e:
            logger.error(f"💥 Неожиданная ошибка: {e}", exc_info=True)
            logger.info(f"⏳ Перезапуск через {retry_delay}с...")
            await asyncio.sleep(retry_delay)
        finally:
            try:
                await bot.session.close()
            except Exception:
                pass


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("👋 До свидания!")
