"""
utils/logger.py — Красивый консольный лог с цветами и иконками.
"""

import logging
import sys
from datetime import datetime


# ── ANSI цвета ────────────────────────────────────────────
class Colors:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"

    BLACK   = "\033[30m"
    RED     = "\033[31m"
    GREEN   = "\033[32m"
    YELLOW  = "\033[33m"
    BLUE    = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN    = "\033[36m"
    WHITE   = "\033[37m"

    BG_RED     = "\033[41m"
    BG_GREEN   = "\033[42m"
    BG_YELLOW  = "\033[43m"
    BG_BLUE    = "\033[44m"
    BG_MAGENTA = "\033[45m"
    BG_CYAN    = "\033[46m"


# ── Форматтер ─────────────────────────────────────────────
class ColorFormatter(logging.Formatter):
    LEVEL_STYLES = {
        logging.DEBUG:    (Colors.DIM + Colors.WHITE,    "  DBG "),
        logging.INFO:     (Colors.BOLD + Colors.CYAN,    " INFO "),
        logging.WARNING:  (Colors.BOLD + Colors.YELLOW,  " WARN "),
        logging.ERROR:    (Colors.BOLD + Colors.RED,     "  ERR "),
        logging.CRITICAL: (Colors.BOLD + Colors.BG_RED,  " CRIT "),
    }

    def format(self, record: logging.LogRecord) -> str:
        color, label = self.LEVEL_STYLES.get(record.levelno, (Colors.WHITE, "  ??? "))
        ts = datetime.now().strftime("%H:%M:%S")

        time_part    = f"{Colors.DIM}{ts}{Colors.RESET}"
        level_part   = f"{color}{label}{Colors.RESET}"
        name_part    = f"{Colors.BOLD}{Colors.BLUE}{record.name}{Colors.RESET}"
        msg_part     = self.formatMessage(record)

        return f"{time_part} {level_part} {name_part}  {msg_part}"


def setup_logger(name: str = "overbid_bot") -> logging.Logger:
    """Настраивает и возвращает logger с красивым форматированием."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(ColorFormatter())
        logger.addHandler(handler)

    # Замолчать лишние логи aiogram/aiohttp
    logging.getLogger("aiogram").setLevel(logging.WARNING)
    logging.getLogger("aiohttp").setLevel(logging.WARNING)

    return logger


# ── Готовый экземпляр ─────────────────────────────────────
logger = setup_logger()


# ── Специализированные логи ───────────────────────────────
def log_shift_on(chat_title: str, chat_id: int, admin: str) -> None:
    logger.info(
        f"✅ Режим перебива ВКЛЮЧЁН  │ чат: {Colors.YELLOW}{chat_title}{Colors.RESET}"
        f" ({chat_id})  │ админ: {Colors.GREEN}{admin}{Colors.RESET}"
    )


def log_shift_off(chat_title: str, chat_id: int, admin: str) -> None:
    logger.info(
        f"🛑 Режим перебива ВЫКЛЮЧЕН │ чат: {Colors.YELLOW}{chat_title}{Colors.RESET}"
        f" ({chat_id})  │ админ: {Colors.GREEN}{admin}{Colors.RESET}"
    )


def log_overbid(chat_title: str, chat_id: int, username: str, word: str) -> None:
    logger.info(
        f"🔥 ПЕРЕБИВ  │ чат: {Colors.YELLOW}{chat_title}{Colors.RESET}"
        f" ({chat_id})  │ юзер: {Colors.MAGENTA}@{username}{Colors.RESET}"
        f"  │ слово: «{Colors.CYAN}{word}{Colors.RESET}»"
    )


def log_antispam(username: str, chat_id: int, seconds_left: float) -> None:
    logger.debug(
        f"🚫 Антиспам │ @{username} в чате {chat_id} │"
        f" ещё {seconds_left:.1f}с"
    )
