"""
middleware/logging_middleware.py — Middleware для логирования входящих апдейтов.
Логирует команды для удобства отладки.
"""

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from utils.logger import logger


class LoggingMiddleware(BaseMiddleware):
    """Логирует входящие сообщения с командами."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        if isinstance(event, Message) and event.text and event.text.startswith("/"):
            user = event.from_user
            uname = f"@{user.username}" if user and user.username else (user.full_name if user else "unknown")
            chat = event.chat.title or str(event.chat.id)
            logger.debug(
                f"📩 Команда: {event.text.split()[0]!r}  │  "
                f"от {uname}  │  чат: {chat}"
            )

        return await handler(event, data)
