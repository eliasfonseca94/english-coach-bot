"""
Tests for database.py — run with:  pytest
"""

import sys
from datetime import date
from pathlib import Path

# Make the project root importable when running pytest from anywhere
sys.path.insert(0, str(Path(__file__).parent.parent))

import database as db


def setup_function():
    """Fresh in-memory-ish DB per test: point to a temp file and re-init."""
    db.DB_PATH = Path(__file__).parent / "test_coach.db"
    if db.DB_PATH.exists():
        db.DB_PATH.unlink()
    db.init_db()


def teardown_function():
    if db.DB_PATH.exists():
        db.DB_PATH.unlink()


def test_save_and_get_history():
    db.save_message(1, "user", "Hello!")
    db.save_message(1, "model", "Hi! 📝 Corrections: perfect!")

    history = db.get_history(1)
    assert len(history) == 2
    assert history[0] == {"role": "user", "content": "Hello!"}
    assert history[1]["role"] == "model"


def test_history_is_per_user():
    db.save_message(1, "user", "User one msg")
    db.save_message(2, "user", "User two msg")

    assert len(db.get_history(1)) == 1
    assert db.get_history(2)[0]["content"] == "User two msg"


def test_history_window_limit():
    for i in range(30):
        db.save_message(1, "user", f"msg {i}")

    history = db.get_history(1, limit=20)
    assert len(history) == 20
    # Should keep the MOST RECENT messages, in chronological order
    assert history[-1]["content"] == "msg 29"
    assert history[0]["content"] == "msg 10"


def test_clear_history():
    db.save_message(1, "user", "something")
    db.clear_history(1)
    assert db.get_history(1) == []


def test_stats_counts_user_messages_only():
    db.save_message(1, "user", "one")
    db.save_message(1, "model", "reply")
    db.save_message(1, "user", "two")

    stats = db.get_stats(1)
    assert stats["total_msgs"] == 2
    assert stats["days_practiced"] == 1
    assert stats["streak"] == 1


def test_stats_empty_user():
    stats = db.get_stats(999)
    assert stats == {"total_msgs": 0, "days_practiced": 0, "streak": 0}
