"""
Модуль работы с базой данных SQLite.
Хранит варны пользователей по чатам.
"""
import sqlite3
from datetime import datetime
from contextlib import contextmanager

DB_PATH = "moderator.db"


def init_db():
    """Создаёт таблицы при первом запуске."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS warns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                reason TEXT,
                admin_id INTEGER,
                created_at TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                chat_id INTEGER PRIMARY KEY,
                max_warns INTEGER DEFAULT 3
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ranks (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                rank_level INTEGER NOT NULL DEFAULT 1,
                set_by INTEGER,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (chat_id, user_id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS members (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                first_seen_at TEXT NOT NULL,
                PRIMARY KEY (chat_id, user_id)
            )
        """)
        conn.commit()


@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    try:
        yield conn
    finally:
        conn.close()


def add_warn(chat_id: int, user_id: int, reason: str, admin_id: int) -> int:
    """Добавляет варн и возвращает текущее количество варнов пользователя."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO warns (chat_id, user_id, reason, admin_id, created_at) VALUES (?, ?, ?, ?, ?)",
            (chat_id, user_id, reason, admin_id, datetime.utcnow().isoformat())
        )
        conn.commit()
        return count_warns(chat_id, user_id)


def count_warns(chat_id: int, user_id: int) -> int:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM warns WHERE chat_id = ? AND user_id = ?",
            (chat_id, user_id)
        )
        return cur.fetchone()[0]


def reset_warns(chat_id: int, user_id: int):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM warns WHERE chat_id = ? AND user_id = ?",
            (chat_id, user_id)
        )
        conn.commit()


def get_warns_list(chat_id: int, user_id: int):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT reason, created_at FROM warns WHERE chat_id = ? AND user_id = ? ORDER BY created_at",
            (chat_id, user_id)
        )
        return cur.fetchall()


def set_max_warns(chat_id: int, max_warns: int):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO settings (chat_id, max_warns) VALUES (?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET max_warns = ?",
            (chat_id, max_warns, max_warns)
        )
        conn.commit()


def get_max_warns(chat_id: int) -> int:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT max_warns FROM settings WHERE chat_id = ?", (chat_id,))
        row = cur.fetchone()
        return row[0] if row else 3


# ---------------------------------------------------------------------------
# Ранги
# ---------------------------------------------------------------------------

def set_rank(chat_id: int, user_id: int, rank_level: int, set_by: int):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO ranks (chat_id, user_id, rank_level, set_by, updated_at) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(chat_id, user_id) DO UPDATE SET rank_level = ?, set_by = ?, updated_at = ?",
            (chat_id, user_id, rank_level, set_by, datetime.utcnow().isoformat(),
             rank_level, set_by, datetime.utcnow().isoformat())
        )
        conn.commit()


def get_rank(chat_id: int, user_id: int) -> int:
    """Возвращает уровень ранга (1 = Стажёр по умолчанию, если не назначен)."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT rank_level FROM ranks WHERE chat_id = ? AND user_id = ?",
            (chat_id, user_id)
        )
        row = cur.fetchone()
        return row[0] if row else 0


# ---------------------------------------------------------------------------
# Участники (дата первого появления в чате)
# ---------------------------------------------------------------------------

def touch_member(chat_id: int, user_id: int):
    """Записывает первое появление пользователя в чате, если его ещё не было."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO members (chat_id, user_id, first_seen_at) VALUES (?, ?, ?) "
            "ON CONFLICT(chat_id, user_id) DO NOTHING",
            (chat_id, user_id, datetime.utcnow().isoformat())
        )
        conn.commit()


def get_first_seen(chat_id: int, user_id: int):
    """Возвращает дату первого появления (ISO-строка) или None, если неизвестно."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT first_seen_at FROM members WHERE chat_id = ? AND user_id = ?",
            (chat_id, user_id)
        )
        row = cur.fetchone()
        return row[0] if row else None
