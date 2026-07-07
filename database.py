"""
database.py — SQLite persistence for the English Coach Bot.

Why SQLite: zero cost, zero servers, one file on disk.
The conversation history survives restarts, and we can track
practice stats over time.
"""

import sqlite3
from datetime import date, datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "coach.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables if they don't exist. Safe to call on every startup."""
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                role       TEXT    NOT NULL CHECK (role IN ('user', 'model')),
                content    TEXT    NOT NULL,
                created_at TEXT    NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_messages_user
                ON messages (user_id, id);

            CREATE TABLE IF NOT EXISTS practice_days (
                user_id INTEGER NOT NULL,
                day     TEXT    NOT NULL,
                msgs    INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_id, day)
            );
            """
        )


# ---------- Conversation history ----------

def save_message(user_id: int, role: str, content: str) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO messages (user_id, role, content) VALUES (?, ?, ?)",
            (user_id, role, content),
        )
        if role == "user":
            conn.execute(
                """
                INSERT INTO practice_days (user_id, day, msgs) VALUES (?, ?, 1)
                ON CONFLICT (user_id, day) DO UPDATE SET msgs = msgs + 1
                """,
                (user_id, date.today().isoformat()),
            )


def get_history(user_id: int, limit: int = 20) -> list[dict]:
    """Return the last `limit` messages as neutral {role, content} dicts.

    The storage layer knows nothing about Gemini — the coach module
    converts to whatever the AI SDK expects. Limiting the history keeps
    every request small, which keeps us comfortably inside the free tier.
    """
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT role, content FROM messages
            WHERE user_id = ?
            ORDER BY id DESC LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    # Reverse to chronological order
    return [
        {"role": row["role"], "content": row["content"]}
        for row in reversed(rows)
    ]


def clear_history(user_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))


# ---------- Practice stats ----------

def get_stats(user_id: int) -> dict:
    """Total messages, days practiced, and current daily streak."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT day, msgs FROM practice_days WHERE user_id = ? ORDER BY day DESC",
            (user_id,),
        ).fetchall()

    total_msgs = sum(row["msgs"] for row in rows)
    days_practiced = len(rows)

    # Streak: consecutive days ending today (or yesterday, to be kind)
    streak = 0
    expected = date.today()
    for row in rows:
        day = date.fromisoformat(row["day"])
        if day == expected:
            streak += 1
            expected = date.fromordinal(expected.toordinal() - 1)
        elif streak == 0 and (date.today().toordinal() - day.toordinal()) == 1:
            # Practiced yesterday but not yet today — streak still alive
            streak += 1
            expected = date.fromordinal(day.toordinal() - 1)
        else:
            break

    return {
        "total_msgs": total_msgs,
        "days_practiced": days_practiced,
        "streak": streak,
    }
