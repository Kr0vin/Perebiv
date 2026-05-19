"""
database/db.py — Работа с SQLite через aiosqlite.
Все операции асинхронные.
"""

import aiosqlite
import os
from config import DB_PATH, DEFAULT_KEYWORDS, DEFAULT_TEMPLATE, DEFAULT_TIMER_MINUTES


# ── Инициализация ─────────────────────────────────────────

async def init_db() -> None:
    """Создаёт таблицы при первом запуске."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            -- Настройки чата (режим, шаблон, таймер)
            CREATE TABLE IF NOT EXISTS chat_settings (
                chat_id       INTEGER PRIMARY KEY,
                shift_on      INTEGER NOT NULL DEFAULT 0,
                template      TEXT    NOT NULL DEFAULT '',
                timer_minutes INTEGER NOT NULL DEFAULT 5
            );

            -- Ключевые слова для каждого чата
            CREATE TABLE IF NOT EXISTS keywords (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                word    TEXT    NOT NULL,
                UNIQUE(chat_id, word)
            );

            -- Антиспам: последний триггер пользователя в чате
            CREATE TABLE IF NOT EXISTS antispam (
                chat_id     INTEGER NOT NULL,
                user_id     INTEGER NOT NULL,
                last_trigger REAL   NOT NULL DEFAULT 0,
                PRIMARY KEY (chat_id, user_id)
            );

            -- Исключённые пользователи (не триггерят перебив)
            CREATE TABLE IF NOT EXISTS excluded_users (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id  INTEGER NOT NULL,
                username TEXT    NOT NULL,
                UNIQUE(chat_id, username)
            );
        """)
        # Миграция: добавить колонки если их нет (для уже существующих БД)
        for migration in [
            "ALTER TABLE chat_settings ADD COLUMN timer_minutes INTEGER NOT NULL DEFAULT 300",
            "ALTER TABLE chat_settings ADD COLUMN ignore_admins INTEGER NOT NULL DEFAULT 0",
            # Миграция старых значений: если значение <= 1440, это были минуты — умножаем на 60
            "UPDATE chat_settings SET timer_minutes = timer_minutes * 60 WHERE timer_minutes <= 1440",
        ]:
            try:
                await db.execute(migration)
            except Exception:
                pass  # Колонка уже существует
        await db.commit()


# ── Настройки чата ────────────────────────────────────────

async def get_shift_status(chat_id: int) -> bool:
    """Возвращает True если режим перебива включён."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT shift_on FROM chat_settings WHERE chat_id = ?", (chat_id,)
        ) as cur:
            row = await cur.fetchone()
            return bool(row[0]) if row else False


async def set_shift_status(chat_id: int, status: bool) -> None:
    """Включает или выключает режим перебива."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO chat_settings (chat_id, shift_on)
            VALUES (?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET shift_on = excluded.shift_on
        """, (chat_id, int(status)))
        await db.commit()


async def get_template(chat_id: int) -> str:
    """Возвращает шаблон сообщения для чата."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT template FROM chat_settings WHERE chat_id = ?", (chat_id,)
        ) as cur:
            row = await cur.fetchone()
            if row and row[0]:
                return row[0]
            return DEFAULT_TEMPLATE


async def set_template(chat_id: int, template: str) -> None:
    """Сохраняет шаблон сообщения для чата."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO chat_settings (chat_id, template)
            VALUES (?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET template = excluded.template
        """, (chat_id, template))
        await db.commit()


# ── Таймер ───────────────────────────────────────────────

async def get_timer(chat_id: int) -> int:
    """Возвращает кол-во секунд таймера для чата."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT timer_minutes FROM chat_settings WHERE chat_id = ?", (chat_id,)
        ) as cur:
            row = await cur.fetchone()
            return int(row[0]) if row else DEFAULT_TIMER_MINUTES


async def set_timer(chat_id: int, seconds: int) -> None:
    """Сохраняет кол-во секунд таймера для чата."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO chat_settings (chat_id, timer_minutes)
            VALUES (?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET timer_minutes = excluded.timer_minutes
        """, (chat_id, seconds))
        await db.commit()


# ── Ключевые слова ────────────────────────────────────────

async def get_keywords(chat_id: int) -> list[str]:
    """Возвращает список ключевых слов для чата."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT word FROM keywords WHERE chat_id = ?", (chat_id,)
        ) as cur:
            rows = await cur.fetchall()
            if rows:
                return [r[0] for r in rows]
            # Если слов нет — вернуть дефолтные
            return DEFAULT_KEYWORDS.copy()


async def add_keyword(chat_id: int, word: str) -> bool:
    """Добавляет ключевое слово. Возвращает False если уже существует."""
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO keywords (chat_id, word) VALUES (?, ?)",
                (chat_id, word.lower())
            )
            await db.commit()
            return True
    except aiosqlite.IntegrityError:
        return False


async def delete_keyword(chat_id: int, word: str) -> bool:
    """Удаляет ключевое слово. Возвращает False если не найдено."""
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "DELETE FROM keywords WHERE chat_id = ? AND word = ?",
            (chat_id, word.lower())
        )
        await db.commit()
        return cur.rowcount > 0


# ── Антиспам ──────────────────────────────────────────────

async def get_last_trigger(chat_id: int, user_id: int) -> float:
    """Возвращает timestamp последнего триггера пользователя."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT last_trigger FROM antispam WHERE chat_id = ? AND user_id = ?",
            (chat_id, user_id)
        ) as cur:
            row = await cur.fetchone()
            return row[0] if row else 0.0


async def set_last_trigger(chat_id: int, user_id: int, timestamp: float) -> None:
    """Обновляет timestamp последнего триггера пользователя."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO antispam (chat_id, user_id, last_trigger)
            VALUES (?, ?, ?)
            ON CONFLICT(chat_id, user_id) DO UPDATE SET last_trigger = excluded.last_trigger
        """, (chat_id, user_id, timestamp))
        await db.commit()


# ── Ignore Admins ─────────────────────────────────────────

async def get_ignore_admins(chat_id: int) -> bool:
    """Возвращает True если обычные админы чата игнорируются."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT ignore_admins FROM chat_settings WHERE chat_id = ?", (chat_id,)
        ) as cur:
            row = await cur.fetchone()
            return bool(row[0]) if row else False


async def set_ignore_admins(chat_id: int, value: bool) -> None:
    """Включает или выключает игнорирование обычных админов."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO chat_settings (chat_id, ignore_admins)
            VALUES (?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET ignore_admins = excluded.ignore_admins
        """, (chat_id, int(value)))
        await db.commit()


# ── Исключённые пользователи ──────────────────────────────

async def get_excluded_users(chat_id: int) -> list[str]:
    """Возвращает список исключённых username для чата."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT username FROM excluded_users WHERE chat_id = ? ORDER BY username",
            (chat_id,)
        ) as cur:
            rows = await cur.fetchall()
            return [r[0] for r in rows]


async def add_excluded_user(chat_id: int, username: str) -> bool:
    """Добавляет username в исключения. Возвращает False если уже есть."""
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO excluded_users (chat_id, username) VALUES (?, ?)",
                (chat_id, username.lstrip("@").lower())
            )
            await db.commit()
            return True
    except aiosqlite.IntegrityError:
        return False


async def delete_excluded_user(chat_id: int, username: str) -> bool:
    """Удаляет username из исключений. Возвращает False если не найден."""
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "DELETE FROM excluded_users WHERE chat_id = ? AND username = ?",
            (chat_id, username.lstrip("@").lower())
        )
        await db.commit()
        return cur.rowcount > 0


async def is_user_excluded(chat_id: int, username: str) -> bool:
    """Проверяет, находится ли username в списке исключений."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT 1 FROM excluded_users WHERE chat_id = ? AND username = ?",
            (chat_id, username.lstrip("@").lower())
        ) as cur:
            return await cur.fetchone() is not None
