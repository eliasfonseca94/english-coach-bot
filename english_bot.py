"""
English Coach Bot v3 — Telegram + Gemini (free tier)
Talk about anything, get instant English feedback.

New in v3:
- Optional user whitelist (keep strangers off your free tier)
- Long replies split safely (Telegram's 4096-char limit)
- "typing..." indicator while Gemini thinks
- Automatic retry with backoff on transient API errors

Run:  python english_bot.py
"""

import logging
import os
import time

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import coach
import database as db

load_dotenv()
TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]

# Optional: comma-separated Telegram user IDs allowed to use the bot.
# Empty = open to anyone who finds it. Recommended: set it to your own ID
# so strangers can't consume your Gemini free tier.
ALLOWED_USER_IDS: set[int] = {
    int(uid) for uid in os.environ.get("ALLOWED_USER_IDS", "").split(",") if uid.strip()
}

TELEGRAM_MAX_CHARS = 4096

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# ---- Simple per-user throttle (protects the free tier from spam) ----
MIN_SECONDS_BETWEEN_MSGS = 2
_last_msg_at: dict[int, float] = {}


def is_throttled(user_id: int, now: float | None = None) -> bool:
    """True if this user sent a message too recently."""
    now = time.monotonic() if now is None else now
    if now - _last_msg_at.get(user_id, 0) < MIN_SECONDS_BETWEEN_MSGS:
        return True
    _last_msg_at[user_id] = now
    return False


def is_allowed(user_id: int) -> bool:
    """True if the whitelist is empty (open bot) or the user is on it."""
    return not ALLOWED_USER_IDS or user_id in ALLOWED_USER_IDS


def split_message(text: str, limit: int = TELEGRAM_MAX_CHARS) -> list[str]:
    """Split long text into Telegram-safe chunks, preferring newline breaks."""
    if len(text) <= limit:
        return [text]
    chunks = []
    while text:
        if len(text) <= limit:
            chunks.append(text)
            break
        cut = text.rfind("\n", 0, limit)
        if cut <= 0:
            cut = limit
        chunks.append(text[:cut])
        text = text[cut:].lstrip("\n")
    return chunks


async def _reply(update: Update, text: str) -> None:
    """Reply, splitting into multiple messages if needed."""
    for chunk in split_message(text):
        await update.message.reply_text(chunk)


# ---- Handlers ----

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update.effective_user.id):
        return
    await update.message.reply_text(
        "Hey! 🇬🇧 I'm your English coach. Talk to me about anything — "
        "cars, AWS, the gym — and I'll correct your English as we go.\n\n"
        "Commands:\n"
        "/quiz — translation drill\n"
        "/stats — your practice stats\n"
        "/reset — wipe our conversation history\n"
        "/help — how it works"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update.effective_user.id):
        return
    await update.message.reply_text(
        "Just write to me in English about any topic. I'll reply and then "
        "correct your mistakes with a short explanation in Spanish. 💪\n\n"
        "Your conversation is saved, so I remember context even if the "
        "bot restarts. Use /reset if you want a clean slate."
    )


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update.effective_user.id):
        return
    s = db.get_stats(update.effective_user.id)
    await update.message.reply_text(
        f"📊 Your practice stats:\n\n"
        f"🔥 Streak: {s['streak']} day(s)\n"
        f"📅 Days practiced: {s['days_practiced']}\n"
        f"💬 Messages sent: {s['total_msgs']}\n\n"
        f"Keep grinding!"
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update.effective_user.id):
        return
    db.clear_history(update.effective_user.id)
    await update.message.reply_text("🧹 History wiped. Fresh start — talk to me!")


async def quiz(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    if not is_allowed(user_id):
        return
    try:
        await update.message.chat.send_action(ChatAction.TYPING)
        reply = coach.quiz_question(user_id)
        await _reply(update, reply)
    except Exception:
        logger.exception("Quiz error for user %s", user_id)
        await update.message.reply_text("⚠️ Something went wrong. Try again!")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id

    if not is_allowed(user_id):
        logger.info("Blocked message from non-whitelisted user %s", user_id)
        return
    if is_throttled(user_id):
        return  # silently drop ultra-rapid messages

    try:
        await update.message.chat.send_action(ChatAction.TYPING)
        reply = coach.coach_reply(user_id, update.message.text)
        await _reply(update, reply)
    except Exception:
        logger.exception("Error handling message from user %s", user_id)
        await update.message.reply_text(
            "⚠️ Something went wrong. Try again in a few seconds, "
            "or send /reset to start over."
        )


def main() -> None:
    db.init_db()
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("quiz", quiz))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    if ALLOWED_USER_IDS:
        logger.info("Whitelist active: %d user(s)", len(ALLOWED_USER_IDS))
    else:
        logger.warning("Bot is OPEN to anyone — set ALLOWED_USER_IDS in .env")
    logger.info("Bot v3 running... (Ctrl+C to stop)")
    app.run_polling()


if __name__ == "__main__":
    main()
