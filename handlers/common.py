"""
handlers/common.py — Общие команды бота: /start, /help, /status.
"""

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from database.db import get_shift_status, get_keywords, get_template, get_timer, get_ignore_admins, get_excluded_users
from utils.helpers import wrap_in_frame, get_moscow_time, format_timer_label

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    """Приветствие при старте."""
    await message.reply(
        "👋 <b>OverbidBot запущен!</b>\n"
        "Слежу за ставками и фиксирую перебивы.\n\n"
        "📌 <b>Команды:</b>\n"
        "/startshift — включить режим\n"
        "/stopshift — выключить режим\n"
        "/status — статус бота\n"
        "/timer — текущий таймер\n"
        "/settimer — установить таймер\n"
        "/words — ключевые слова\n"
        "/setword — добавить слово\n"
        "/delword — удалить слово\n"
        "/settemplate — изменить шаблон\n"
        "/resettemplate — сбросить шаблон\n"
        "/ignoreAdmins — запретить командовать всем админам\n"
        "/unignoreAdmins — разрешить снова\n"
        "/addexclude — не триггерить перебив от юзера\n"
        "/delexclude — удалить из исключений\n"
        "/excludes — список исключений\n"
        "/help — справка",
        parse_mode="HTML"
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    """Полная справка по командам."""
    await message.reply(
        "📖 <b>Справка OverbidBot</b>\n\n"
        "<b>Режим перебива:</b>\n"
        "/startshift — включить\n"
        "/stopshift — выключить\n"
        "/status — текущий статус\n\n"
        "<b>Таймер:</b>\n"
        "/timer — показать таймер\n"
        "/settimer <i>минуты</i> — установить (пр: <code>/settimer 5</code>)\n\n"
        "<b>Ключевые слова:</b>\n"
        "/words — список триггеров\n"
        "/setword <i>слово</i> — добавить\n"
        "/delword <i>слово</i> — удалить\n\n"
        "<b>Шаблон:</b>\n"
        "/settemplate — изменить шаблон\n"
        "/resettemplate — сбросить к стандартному\n"
        "Плейсхолдеры: <code>{user}</code> <code>{winner_time}</code> <code>{time}</code> <code>{timer}</code> <code>{chat}</code> <code>{emoji}</code>\n\n"
        "<b>Права доступа:</b>\n"
        "/ignoreAdmins — только владелец управляет ботом\n"
        "/unignoreAdmins — снова все админы\n\n"
        "<b>Исключения из перебива:</b>\n"
        "/addexclude @username — не триггерить от этого юзера\n"
        "/delexclude @username — убрать из исключений\n"
        "/excludes — список исключённых",
        parse_mode="HTML"
    )


@router.message(Command("status"))
async def cmd_status(message: Message) -> None:
    """Показывает текущий статус бота в чате."""
    chat_id = message.chat.id
    shift_on = await get_shift_status(chat_id)
    keywords = await get_keywords(chat_id)
    template = await get_template(chat_id)
    timer_minutes = await get_timer(chat_id)
    ignore_admins = await get_ignore_admins(chat_id)
    excluded = await get_excluded_users(chat_id)

    status_icon = "✅ Включён" if shift_on else "🛑 Выключен"
    words_str = ", ".join(f"<code>{w}</code>" for w in keywords[:10])
    if len(keywords) > 10:
        words_str += f" и ещё {len(keywords) - 10}..."

    excluded_str = ", ".join(f"@{u}" for u in excluded[:5]) if excluded else "нет"
    if len(excluded) > 5:
        excluded_str += f" и ещё {len(excluded) - 5}..."

    await message.reply(
        f"📊 <b>Статус OverbidBot</b>\n\n"
        f"🔘 Режим: <b>{status_icon}</b>\n"
        f"⏱ Таймер: <b>{format_timer_label(timer_minutes)}</b>\n"
        f"🔒 Только владелец: <b>{'да' if ignore_admins else 'нет'}</b>\n"
        f"🕐 Время МСК: <b>{get_moscow_time()}</b>\n\n"
        f"📋 Слова ({len(keywords)}): {words_str}\n\n"
        f"🚫 Исключения: {excluded_str}\n\n"
        f"📝 Шаблон: <code>{template[:80]}{'...' if len(template) > 80 else ''}</code>",
        parse_mode="HTML"
    )
