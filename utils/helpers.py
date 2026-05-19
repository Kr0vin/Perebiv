"""
utils/helpers.py — Вспомогательные функции.
"""

import random
import time
import pytz
from datetime import datetime, timedelta

from config import RANDOM_EMOJIS, MOSCOW_TZ, ANTISPAM_SECONDS
from database.db import get_last_trigger, set_last_trigger


def get_moscow_time() -> str:
    """Возвращает текущее время МСК в формате HH:MM:SS."""
    tz = pytz.timezone(MOSCOW_TZ)
    now = datetime.now(tz)
    return now.strftime("%H:%M:%S")


def get_moscow_time_plus(minutes: int) -> str:
    """Возвращает время МСК + N минут в формате HH:MM:SS."""
    tz = pytz.timezone(MOSCOW_TZ)
    future = datetime.now(tz) + timedelta(minutes=minutes)
    return future.strftime("%H:%M:%S")


def get_moscow_time_plus(seconds: int) -> str:
    """Возвращает время МСК + N секунд в формате HH:MM:SS."""
    tz = pytz.timezone(MOSCOW_TZ)
    future = datetime.now(tz) + timedelta(seconds=seconds)
    return future.strftime("%H:%M:%S")


def format_timer_label(seconds: int) -> str:
    """Превращает секунды в читаемую строку: 90 → '1 мин 30 сек', 300 → '5 мин', 3600 → '1 ч'."""
    if seconds < 60:
        return f"{seconds} сек"
    minutes, secs = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes} мин {secs} сек" if secs else f"{minutes} мин"
    hours, mins = divmod(minutes, 60)
    parts = f"{hours} ч"
    if mins:
        parts += f" {mins} мин"
    if secs:
        parts += f" {secs} сек"
    return parts


def get_random_emoji() -> str:
    """Возвращает случайный эмодзи из списка."""
    return random.choice(RANDOM_EMOJIS)


def wrap_in_frame(text: str) -> str:
    """
    Оборачивает текст в красивую рамку в стиле Telegram Dark.
    Используется для всех системных сообщений бота.
    """
    border_top    = "╔══════════════════════╗"
    border_bottom = "╚══════════════════════╝"
    return f"<code>{border_top}</code>\n{text}\n<code>{border_bottom}</code>"


async def check_antispam(chat_id: int, user_id: int) -> tuple[bool, float]:
    """
    Проверяет антиспам для пользователя.
    Возвращает (allowed, seconds_left).
    """
    now = time.time()
    last = await get_last_trigger(chat_id, user_id)
    elapsed = now - last

    if elapsed < ANTISPAM_SECONDS:
        seconds_left = ANTISPAM_SECONDS - elapsed
        return False, round(seconds_left, 1)

    await set_last_trigger(chat_id, user_id, now)
    return True, 0.0


def contains_keyword(text: str, keywords: list[str]) -> str | None:
    """
    Проверяет, содержит ли текст одно из ключевых слов.
    Возвращает найденное слово или None.
    - Нечувствительно к регистру
    - Поддерживает однобуквенные слова (х, к, ч...)
    - Игнорирует знаки препинания вокруг слов
    """
    import re
    text_lower = text.lower().strip()

    # Разбиваем текст на токены, убирая пунктуацию по краям каждого слова
    tokens = set(re.split(r'[\s,!?.;:\-]+', text_lower))
    tokens.discard("")

    for kw in keywords:
        kw_lower = kw.lower().strip()
        if not kw_lower:
            continue

        # Если сообщение ЦЕЛИКОМ равно ключевому слову
        if text_lower == kw_lower:
            return kw

        # Точное совпадение по токену (работает для "х", "к" и т.д.)
        if kw_lower in tokens:
            return kw

        # Вхождение как подстрока (для многосимвольных слов)
        if len(kw_lower) > 1 and kw_lower in text_lower:
            return kw

    return None


    return None
