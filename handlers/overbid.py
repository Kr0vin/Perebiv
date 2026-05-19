"""
handlers/overbid.py — Аукционный перебив.

Логика:
  - Кто-то пишет → бот отвечает «@user перебил, победитель в HH:MM:SS»
  - Если кто-то пишет снова → таймер сбрасывается, перебивает предыдущего
  - Когда N минут никто не пишет → бот объявляет победителя
"""

import asyncio

from aiogram import Router, F, Bot
from aiogram.types import Message

from database.db import get_shift_status, set_shift_status, get_template, get_timer, is_user_excluded
from utils.helpers import (
    check_antispam,
    get_random_emoji,
    get_moscow_time,
    get_moscow_time_plus,
)
from utils.logger import logger, log_overbid, log_antispam

router = Router()

# chat_id -> {username, user_id, task, message_id}
_auctions: dict[int, dict] = {}


def build_overbid_msg(template: str, username: str, chat_title: str, timer_minutes: int) -> str:
    emoji = get_random_emoji()
    now_time = get_moscow_time()
    winner_time = get_moscow_time_plus(timer_minutes)
    try:
        body = template.format(
            user=username,
            time=now_time,
            winner_time=winner_time,
            chat=chat_title,
            emoji=emoji,
            timer=timer_minutes,
        )
    except (KeyError, ValueError):
        body = (
            f"<b>@{username}</b> перебил сообщение!\n"
            f"Победитель определится в <b>{winner_time}</b> по МСК."
        )
    return body


def build_winner_msg(username: str) -> str:
    emoji = get_random_emoji()
    return (
        f"{emoji} <b>@{username}</b> — победитель!\n"
        f"Никто не перебил в отведённое время.\n"
        f"⏰ Время МСК: <b>{get_moscow_time()}</b>"
    )


def build_countdown_msg(seconds_left: int, username: str) -> str:
    """Строит сообщение обратного отсчёта."""
    return (
        f"⚠️ <b>ОСТАЛОСЬ {seconds_left} СЕК.</b>\n"
        f"И <b>@{username}</b> ЗАБЕРЁТ ПРИЗ!!!!"
    )


async def _winner_countdown(
    bot: Bot,
    chat_id: int,
    username: str,
    timer_seconds: int,
    reply_to_msg_id: int,
) -> None:
    """Ждёт N секунд. Если никто не перебил — объявляет победителя.
    За 30, 15, 10, 5, 4, 3, 2, 1 секунд до конца отправляет обратный отсчёт.
    """
    COUNTDOWN_POINTS = [30, 15, 10, 5, 4, 3, 2, 1]

    total_seconds = timer_seconds

    try:
        points = sorted(
            [s for s in COUNTDOWN_POINTS if s < total_seconds],
            reverse=True
        )

        elapsed = 0

        for seconds_left in points:
            wait_until = total_seconds - seconds_left
            sleep_time = wait_until - elapsed

            if sleep_time > 0:
                await asyncio.sleep(sleep_time)
                elapsed = wait_until

            state = _auctions.get(chat_id)
            if not state or state.get("username") != username:
                return

            if not await get_shift_status(chat_id):
                return

            try:
                await bot.send_message(
                    chat_id,
                    build_countdown_msg(seconds_left, username),
                    parse_mode="HTML",
                )
            except Exception as e:
                logger.error(f"Ошибка отправки отсчёта: {e}")

        remaining = total_seconds - elapsed
        if remaining > 0:
            await asyncio.sleep(remaining)

        if not await get_shift_status(chat_id):
            return

        state = _auctions.get(chat_id)
        if not state or state.get("username") != username:
            return

        await bot.send_message(
            chat_id,
            build_winner_msg(username),
            parse_mode="HTML",
            reply_to_message_id=reply_to_msg_id,
        )
        logger.info(f"🏆 ПОБЕДИТЕЛЬ @{username} в чате {chat_id}")
        _auctions.pop(chat_id, None)

        # Автоматически выключаем режим перебива
        await set_shift_status(chat_id, False)
        logger.info(f"🛑 Режим перебива автоматически выключен в чате {chat_id}")

    except asyncio.CancelledError:
        pass
    except Exception as e:
        logger.error(f"Ошибка таймера победителя: {e}")


@router.message(
    F.chat.type.in_({"group", "supergroup"}),
    F.text | F.sticker,
)
async def handle_overbid_trigger(message: Message, bot: Bot) -> None:
    if not message.from_user:
        return

    bot_info = await bot.get_me()
    if message.from_user.id == bot_info.id:
        return

    chat_id = message.chat.id

    if not await get_shift_status(chat_id):
        return

    username = (
        message.from_user.username
        or message.from_user.full_name
        or str(message.from_user.id)
    )
    user_id = message.from_user.id
    text = message.text or (f"[стикер: {message.sticker.emoji}]" if message.sticker else "")

    logger.debug(f"📨 [{message.chat.title}] @{username}: {text!r}")

    # Проверка исключений
    if await is_user_excluded(chat_id, username):
        logger.debug(f"🚫 @{username} в списке исключений, перебив не триггерится")
        return

    chat_title = message.chat.title or "Чат"
    template = await get_template(chat_id)
    timer_minutes = await get_timer(chat_id)

    # Отменяем предыдущий таймер
    prev = _auctions.get(chat_id)
    if prev and not prev["task"].done():
        prev["task"].cancel()
        logger.debug(f"⏹ @{prev['username']} перебит в чате {chat_id}")

    # Отправляем перебив
    reply_text = build_overbid_msg(template, username, chat_title, timer_minutes)
    try:
        sent = await message.reply(reply_text, parse_mode="HTML")
        log_overbid(chat_title, chat_id, username, text[:20])
    except Exception as e:
        logger.error(f"Ошибка отправки перебива: {e}")
        return

    # Запускаем новый таймер
    task = asyncio.create_task(
        _winner_countdown(bot, chat_id, username, timer_minutes, sent.message_id)
    )
    _auctions[chat_id] = {
        "username": username,
        "user_id": user_id,
        "task": task,
        "message_id": sent.message_id,
    }
