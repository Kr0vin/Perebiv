"""
handlers/admin.py — Команды для администраторов.
/startshift, /stopshift, /setword, /delword, /words, /settemplate
"""

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, ChatMemberAdministrator, ChatMemberOwner
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database.db import (
    get_shift_status, set_shift_status,
    get_keywords, add_keyword, delete_keyword,
    get_template, set_template,
    get_timer, set_timer,
    get_ignore_admins, set_ignore_admins,
    get_excluded_users, add_excluded_user, delete_excluded_user,
)
from utils.helpers import wrap_in_frame, get_moscow_time, get_moscow_time_plus, format_timer_label
from utils.logger import logger, log_shift_on, log_shift_off
from config import DEFAULT_TEMPLATE, TIMER_MIN, TIMER_MAX

router = Router()


# ── FSM для /settemplate ──────────────────────────────────
class TemplateForm(StatesGroup):
    waiting_for_template = State()


# ── Проверка прав ─────────────────────────────────────────
async def is_admin(message: Message) -> bool:
    """Проверяет, является ли отправитель администратором.
    
    Если включён режим ignore_admins — разрешено только владельцу чата (Owner).
    Иначе — любому администратору.
    """
    if message.chat.type == "private":
        return True

    try:
        member = await message.chat.get_member(message.from_user.id)
        is_owner = isinstance(member, ChatMemberOwner)
        is_any_admin = isinstance(member, (ChatMemberAdministrator, ChatMemberOwner))

        if not is_any_admin:
            return False

        # Если ignore_admins включён — только owner
        ignore = await get_ignore_admins(message.chat.id)
        if ignore and not is_owner:
            return False

        return True
    except Exception as e:
        logger.error(f"Ошибка проверки прав: {e}")
        return False


async def admin_only(message: Message) -> bool:
    """Отправляет отказ и возвращает False если не админ."""
    if not await is_admin(message):
        await message.reply(
            "🚫 <b>Доступ запрещён</b>\n"
            "Эта команда доступна только администраторам.",
            parse_mode="HTML"
        )
        return False
    return True


# ── /startshift ───────────────────────────────────────────
@router.message(Command("startshift"))
async def cmd_start_shift(message: Message) -> None:
    """Включает режим перебива в чате."""
    if not await admin_only(message):
        return

    chat_id = message.chat.id
    already_on = await get_shift_status(chat_id)

    if already_on:
        await message.reply(
            wrap_in_frame(
                "⚡ <b>Режим перебива</b> уже активен!\n"
                f"🕐 Время МСК: <b>{get_moscow_time()}</b>"
            ),
            parse_mode="HTML"
        )
        return

    await set_shift_status(chat_id, True)

    username = message.from_user.username or message.from_user.full_name
    chat_title = message.chat.title or str(chat_id)
    log_shift_on(chat_title, chat_id, username)

    await message.reply(
        wrap_in_frame(
            "✅ <b>Режим перебива ВКЛЮЧЁН!</b>\n\n"
            "🎯 Бот будет отслеживать сообщения\n"
            f"🕐 Время МСК: <b>{get_moscow_time()}</b>\n\n"
            f"👤 Активировал: @{username}"
        ),
        parse_mode="HTML"
    )


# ── /stopshift ────────────────────────────────────────────
@router.message(Command("stopshift"))
async def cmd_stop_shift(message: Message) -> None:
    """Выключает режим перебива в чате."""
    if not await admin_only(message):
        return

    chat_id = message.chat.id
    already_off = not await get_shift_status(chat_id)

    if already_off:
        await message.reply(
            wrap_in_frame("🛑 Режим перебива уже <b>выключен</b>."),
            parse_mode="HTML"
        )
        return

    await set_shift_status(chat_id, False)

    username = message.from_user.username or message.from_user.full_name
    chat_title = message.chat.title or str(chat_id)
    log_shift_off(chat_title, chat_id, username)

    await message.reply(
        wrap_in_frame(
            "🛑 <b>Режим перебива ВЫКЛЮЧЕН.</b>\n\n"
            f"🕐 Время МСК: <b>{get_moscow_time()}</b>\n"
            f"👤 Остановил: @{username}"
        ),
        parse_mode="HTML"
    )


# ── /setword ──────────────────────────────────────────────
@router.message(Command("setword"))
async def cmd_set_word(message: Message) -> None:
    """Добавляет ключевое слово для триггера."""
    if not await admin_only(message):
        return

    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply(
            "❌ Использование: <code>/setword слово</code>",
            parse_mode="HTML"
        )
        return

    word = args[1].strip().lower()
    chat_id = message.chat.id

    added = await add_keyword(chat_id, word)

    if added:
        await message.reply(
            f"✅ Слово <code>{word}</code> добавлено в список триггеров.",
            parse_mode="HTML"
        )
    else:
        await message.reply(
            f"⚠️ Слово <code>{word}</code> уже есть в списке.",
            parse_mode="HTML"
        )


# ── /delword ──────────────────────────────────────────────
@router.message(Command("delword"))
async def cmd_del_word(message: Message) -> None:
    """Удаляет ключевое слово."""
    if not await admin_only(message):
        return

    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply(
            "❌ Использование: <code>/delword слово</code>",
            parse_mode="HTML"
        )
        return

    word = args[1].strip().lower()
    chat_id = message.chat.id

    deleted = await delete_keyword(chat_id, word)

    if deleted:
        await message.reply(
            f"🗑️ Слово <code>{word}</code> удалено из списка.",
            parse_mode="HTML"
        )
    else:
        await message.reply(
            f"⚠️ Слово <code>{word}</code> не найдено в списке.",
            parse_mode="HTML"
        )


# ── /words ────────────────────────────────────────────────
@router.message(Command("words"))
async def cmd_words(message: Message) -> None:
    """Показывает список ключевых слов для чата."""
    chat_id = message.chat.id
    words = await get_keywords(chat_id)

    if not words:
        await message.reply("📋 Список ключевых слов пуст.", parse_mode="HTML")
        return

    words_str = "\n".join(f"  • <code>{w}</code>" for w in words)
    await message.reply(
        wrap_in_frame(
            f"📋 <b>Ключевые слова</b> ({len(words)} шт.):\n\n{words_str}"
        ),
        parse_mode="HTML"
    )


# ── /settemplate ──────────────────────────────────────────
@router.message(Command("settemplate"))
async def cmd_set_template(message: Message, state: FSMContext) -> None:
    """Запускает FSM для изменения шаблона сообщения."""
    if not await admin_only(message):
        return

    current = await get_template(message.chat.id)

    await message.reply(
        wrap_in_frame(
            "✏️ <b>Изменение шаблона перебива</b>\n\n"
            "Доступные плейсхолдеры:\n"
            "  <code>{user}</code> — username\n"
            "  <code>{time}</code> — время МСК\n"
            "  <code>{chat}</code> — название чата\n"
            "  <code>{emoji}</code> — случайный эмодзи\n\n"
            f"📌 Текущий шаблон:\n<code>{current}</code>\n\n"
            "Отправь новый шаблон или /cancel для отмены."
        ),
        parse_mode="HTML"
    )
    await state.set_state(TemplateForm.waiting_for_template)
    await state.update_data(chat_id=message.chat.id)


@router.message(TemplateForm.waiting_for_template)
async def process_template(message: Message, state: FSMContext) -> None:
    """Сохраняет новый шаблон."""
    if message.text and message.text.startswith("/cancel"):
        await state.clear()
        await message.reply("❌ Изменение шаблона отменено.")
        return

    data = await state.get_data()
    chat_id = data.get("chat_id", message.chat.id)
    new_template = message.text or ""

    # Валидация: попытка подставить плейсхолдеры
    try:
        new_template.format(user="test", time="00:00:00", chat="test", emoji="🔥")
    except (KeyError, ValueError) as e:
        await message.reply(
            f"❌ Ошибка в шаблоне: <code>{e}</code>\n"
            "Проверь плейсхолдеры и попробуй снова.",
            parse_mode="HTML"
        )
        return

    await set_template(chat_id, new_template)
    await state.clear()

    await message.reply(
        wrap_in_frame(
            "✅ <b>Шаблон сохранён!</b>\n\n"
            f"📌 Новый шаблон:\n<code>{new_template}</code>"
        ),
        parse_mode="HTML"
    )


# ── /resettemplate ────────────────────────────────────────
@router.message(Command("resettemplate"))
async def cmd_reset_template(message: Message) -> None:
    """Сбрасывает шаблон к дефолтному."""
    if not await admin_only(message):
        return

    await set_template(message.chat.id, DEFAULT_TEMPLATE)
    await message.reply(
        wrap_in_frame("🔄 Шаблон сброшен к стандартному."),
        parse_mode="HTML"
    )


# ── /settimer ─────────────────────────────────────────────
def parse_timer_input(raw: str) -> int | None:
    """
    Парсит ввод таймера. Форматы:
      1:30  → 90 секунд
      5     → 5 минут = 300 секунд
      0:45  → 45 секунд
    Возвращает секунды или None если формат неверный.
    """
    raw = raw.strip()
    if ":" in raw:
        parts = raw.split(":", 1)
        if not all(p.isdigit() for p in parts):
            return None
        mins, secs = int(parts[0]), int(parts[1])
        if secs >= 60:
            return None
        return mins * 60 + secs
    elif raw.isdigit():
        return int(raw) * 60
    return None


@router.message(Command("settimer"))
async def cmd_set_timer(message: Message) -> None:
    """
    Устанавливает таймер перебива.
    Использование: /settimer 5 или /settimer 1:30
    """
    if not await admin_only(message):
        return

    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        current = await get_timer(message.chat.id)
        await message.reply(
            f"⏱ <b>Таймер перебива</b>\n\n"
            f"Текущий: <b>{format_timer_label(current)}</b>\n\n"
            f"Использование:\n"
            f"  <code>/settimer 5</code> — 5 минут\n"
            f"  <code>/settimer 1:30</code> — 1 мин 30 сек\n"
            f"  <code>/settimer 0:30</code> — 30 секунд\n\n"
            f"Диапазон: от 10 сек до 24 часов.",
            parse_mode="HTML"
        )
        return

    seconds = parse_timer_input(args[1])
    if seconds is None:
        await message.reply(
            "❌ Неверный формат. Примеры:\n"
            "<code>/settimer 5</code> — 5 минут\n"
            "<code>/settimer 1:30</code> — 1 мин 30 сек",
            parse_mode="HTML"
        )
        return

    if not (TIMER_MIN <= seconds <= TIMER_MAX):
        await message.reply(
            f"❌ Таймер должен быть от <b>10 сек</b> до <b>24 часов</b>.",
            parse_mode="HTML"
        )
        return

    await set_timer(message.chat.id, seconds)

    winner_example = get_moscow_time_plus(seconds)
    logger.info(
        f"⏱ Таймер изменён на {format_timer_label(seconds)}  │  "
        f"чат: {message.chat.title or message.chat.id}"
    )

    await message.reply(
        f"✅ <b>Таймер установлен: {format_timer_label(seconds)}</b>\n\n"
        f"Победитель определится в <b>{winner_example}</b> по МСК\n"
        f"<i>(время рассчитывается от момента перебива)</i>",
        parse_mode="HTML"
    )


# ── /timer ────────────────────────────────────────────────
@router.message(Command("timer"))
async def cmd_timer(message: Message) -> None:
    """Показывает текущий таймер и пример времени победителя."""
    seconds = await get_timer(message.chat.id)
    winner_example = get_moscow_time_plus(seconds)

    await message.reply(
        f"⏱ <b>Текущий таймер: {format_timer_label(seconds)}</b>\n\n"
        f"Если бы перебив был сейчас:\n"
        f"→ победитель в <b>{winner_example}</b> по МСК\n\n"
        f"Изменить: <code>/settimer 5</code> или <code>/settimer 1:30</code>",
        parse_mode="HTML"
    )



# ── /ignoreAdmins ─────────────────────────────────────────
@router.message(Command("ignoreAdmins"))
async def cmd_ignore_admins(message: Message) -> None:
    """Отключает права обычных админов — только владелец чата может управлять ботом."""
    if not await admin_only(message):
        return

    chat_id = message.chat.id

    if await get_ignore_admins(chat_id):
        await message.reply(
            wrap_in_frame("⚠️ Режим <b>ignoreAdmins</b> уже включён."),
            parse_mode="HTML"
        )
        return

    await set_ignore_admins(chat_id, True)
    username = message.from_user.username or message.from_user.full_name

    await message.reply(
        wrap_in_frame(
            "🔒 <b>ignoreAdmins ВКЛЮЧЁН</b>\n\n"
            "Теперь только <b>владелец чата</b> может\n"
            "использовать команды бота.\n\n"
            f"👤 Активировал: @{username}"
        ),
        parse_mode="HTML"
    )
    logger.info(f"🔒 ignoreAdmins включён в чате {chat_id} пользователем @{username}")


# ── /unignoreAdmins ───────────────────────────────────────
@router.message(Command("unignoreAdmins"))
async def cmd_unignore_admins(message: Message) -> None:
    """Возвращает права обычным админам чата."""
    if not await admin_only(message):
        return

    chat_id = message.chat.id

    if not await get_ignore_admins(chat_id):
        await message.reply(
            wrap_in_frame("⚠️ Режим <b>ignoreAdmins</b> уже выключен."),
            parse_mode="HTML"
        )
        return

    await set_ignore_admins(chat_id, False)
    username = message.from_user.username or message.from_user.full_name

    await message.reply(
        wrap_in_frame(
            "🔓 <b>ignoreAdmins ВЫКЛЮЧЕН</b>\n\n"
            "Теперь все <b>администраторы чата</b> могут\n"
            "использовать команды бота.\n\n"
            f"👤 Деактивировал: @{username}"
        ),
        parse_mode="HTML"
    )
    logger.info(f"🔓 ignoreAdmins выключен в чате {chat_id} пользователем @{username}")


# ── /addexclude ───────────────────────────────────────────
@router.message(Command("addexclude"))
async def cmd_add_exclude(message: Message) -> None:
    """Добавляет пользователя в список исключений (не триггерит перебив).
    Использование: /addexclude @username
    """
    if not await admin_only(message):
        return

    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply(
            "❌ Использование: <code>/addexclude @username</code>",
            parse_mode="HTML"
        )
        return

    username = args[1].strip().lstrip("@").lower()
    if not username:
        await message.reply("❌ Укажи username.", parse_mode="HTML")
        return

    added = await add_excluded_user(message.chat.id, username)
    if added:
        await message.reply(
            wrap_in_frame(
                f"✅ <b>@{username}</b> добавлен в исключения.\n\n"
                "Его сообщения не будут триггерить перебив."
            ),
            parse_mode="HTML"
        )
    else:
        await message.reply(
            f"⚠️ <b>@{username}</b> уже в списке исключений.",
            parse_mode="HTML"
        )


# ── /delexclude ───────────────────────────────────────────
@router.message(Command("delexclude"))
async def cmd_del_exclude(message: Message) -> None:
    """Удаляет пользователя из списка исключений.
    Использование: /delexclude @username
    """
    if not await admin_only(message):
        return

    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply(
            "❌ Использование: <code>/delexclude @username</code>",
            parse_mode="HTML"
        )
        return

    username = args[1].strip().lstrip("@").lower()
    deleted = await delete_excluded_user(message.chat.id, username)

    if deleted:
        await message.reply(
            wrap_in_frame(
                f"🗑️ <b>@{username}</b> удалён из исключений.\n\n"
                "Теперь его сообщения снова триггерят перебив."
            ),
            parse_mode="HTML"
        )
    else:
        await message.reply(
            f"⚠️ <b>@{username}</b> не найден в списке исключений.",
            parse_mode="HTML"
        )


# ── /excludes ─────────────────────────────────────────────
@router.message(Command("excludes"))
async def cmd_excludes(message: Message) -> None:
    """Показывает список исключённых пользователей."""
    users = await get_excluded_users(message.chat.id)

    if not users:
        await message.reply(
            wrap_in_frame("📋 Список исключений пуст."),
            parse_mode="HTML"
        )
        return

    users_str = "\n".join(f"  • <b>@{u}</b>" for u in users)
    await message.reply(
        wrap_in_frame(
            f"📋 <b>Исключения из перебива</b> ({len(users)} чел.):\n\n"
            f"{users_str}\n\n"
            "<i>Эти пользователи не триггерят перебив.</i>"
        ),
        parse_mode="HTML"
    )
