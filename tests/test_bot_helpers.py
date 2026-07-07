"""
Tests for the pure helpers in english_bot.py — run with:  pytest
(No Telegram or Gemini connection needed.)
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

# Provide dummy env vars so importing the bot never fails in CI
os.environ.setdefault("TELEGRAM_TOKEN", "dummy-token")
os.environ.setdefault("GEMINI_API_KEY", "dummy-key")

import english_bot as bot


# ---------- split_message ----------

def test_split_short_message_untouched():
    assert bot.split_message("hello") == ["hello"]

def test_split_long_message_respects_limit():
    text = "x" * 10000
    chunks = bot.split_message(text, limit=4096)
    assert all(len(c) <= 4096 for c in chunks)
    assert "".join(chunks) == text

def test_split_prefers_newlines():
    text = "line one\n" + "a" * 50
    chunks = bot.split_message(text, limit=30)
    assert chunks[0] == "line one"  # cut at the newline, not mid-word

def test_split_reassembles_content():
    text = ("párrafo con ñ y emojis 🔥\n" * 500)
    chunks = bot.split_message(text)
    assert "".join(c + "\n" for c in chunks).strip() == text.strip()


# ---------- throttle ----------

def test_throttle_blocks_rapid_messages():
    bot._last_msg_at.clear()
    assert bot.is_throttled(1, now=100.0) is False   # first message passes
    assert bot.is_throttled(1, now=100.5) is True    # 0.5s later → blocked
    assert bot.is_throttled(1, now=103.0) is False   # 3s later → passes

def test_throttle_is_per_user():
    bot._last_msg_at.clear()
    assert bot.is_throttled(1, now=100.0) is False
    assert bot.is_throttled(2, now=100.1) is False   # different user, not blocked


# ---------- whitelist ----------

def test_open_bot_allows_everyone():
    original = bot.ALLOWED_USER_IDS
    bot.ALLOWED_USER_IDS = set()
    try:
        assert bot.is_allowed(12345) is True
    finally:
        bot.ALLOWED_USER_IDS = original

def test_whitelist_blocks_strangers():
    original = bot.ALLOWED_USER_IDS
    bot.ALLOWED_USER_IDS = {111}
    try:
        assert bot.is_allowed(111) is True
        assert bot.is_allowed(999) is False
    finally:
        bot.ALLOWED_USER_IDS = original
