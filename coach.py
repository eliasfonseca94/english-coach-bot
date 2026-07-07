"""
coach.py — Gemini integration and coaching logic.

Uses the current official SDK (`google-genai`) — the older
`google.generativeai` package is deprecated and unmaintained.

Separated from the Telegram layer so the "brain" can be reused
(e.g., a future web app or WhatsApp version) and tested in isolation.
"""

import logging
import os
import time

from google import genai
from google.genai import types

import database as db

logger = logging.getLogger(__name__)

MODEL_NAME = "gemini-2.5-flash"  # current free-tier flash model

SYSTEM_PROMPT = """You are an English coach for a Spanish speaker (Chilean)
targeting IELTS 6.5. For EVERY message the user sends:

1. Reply naturally to what they said — keep the conversation going.
2. Then add a section called "📝 Corrections:" where you:
   - Quote each mistake and show the corrected version
   - Briefly explain WHY in Spanish (1 line per error)
   - If the message was perfect, say so and congratulate them
3. Focus especially on: third conditional, irregular past participles,
   gerunds after prepositions, and Spanish-English false friends.
4. Keep replies short and mobile-friendly. Use plain text, no Markdown.
"""

QUIZ_PROMPT = """Give the user ONE Spanish sentence to translate into English,
targeting a common weak spot for Spanish speakers (third conditional,
irregular participles, gerunds after prepositions, or false friends).
Just the sentence and a short 'Go!' — no answers yet. When they reply,
correct it in the usual format and offer another one.
"""

# How many past messages we send to Gemini per request.
# Small window = small requests = always inside the free tier.
HISTORY_WINDOW = 20

# Retry policy for transient API errors (rate limits, 5xx)
MAX_RETRIES = 3
BACKOFF_BASE_SECONDS = 2  # 2s, 4s, 8s

_client = None


def get_client() -> genai.Client:
    """Lazy init so importing this module never requires an API key
    (keeps tests and tooling simple)."""
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def to_gemini_history(rows: list[dict]) -> list[types.Content]:
    """Convert our neutral DB rows to the SDK's Content objects.

    The DB layer stays framework-agnostic; only this module knows
    what Gemini expects.
    """
    return [
        types.Content(role=row["role"], parts=[types.Part(text=row["content"])])
        for row in rows
    ]


def _extract_text(response) -> str:
    """Safely extract text — Gemini can return empty candidates
    (e.g., safety filters), and `.text` may be None in that case."""
    text = getattr(response, "text", None) or ""
    return text.strip() or (
        "🤔 I couldn't generate a reply for that one. "
        "Try rephrasing your message!"
    )


def _send_with_retry(chat, text: str) -> str:
    """Send a message to Gemini, retrying transient failures with backoff.

    The free tier has per-minute rate limits; a brief backoff usually
    resolves 429s without bothering the user.
    """
    last_error = None
    for attempt in range(MAX_RETRIES):
        try:
            return _extract_text(chat.send_message(text))
        except Exception as exc:  # noqa: BLE001 — SDK raises many types
            last_error = exc
            wait = BACKOFF_BASE_SECONDS * (2 ** attempt)
            logger.warning(
                "Gemini call failed (attempt %d/%d): %s — retrying in %ds",
                attempt + 1, MAX_RETRIES, exc, wait,
            )
            time.sleep(wait)
    raise RuntimeError(f"Gemini failed after {MAX_RETRIES} attempts") from last_error


def coach_reply(user_id: int, text: str) -> str:
    """Persist the user message, ask Gemini with recent history, persist reply."""
    db.save_message(user_id, "user", text)
    history = db.get_history(user_id, limit=HISTORY_WINDOW)

    chat = get_client().chats.create(
        model=MODEL_NAME,
        config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
        history=to_gemini_history(history[:-1]),  # all but the new msg
    )
    reply = _send_with_retry(chat, text)

    db.save_message(user_id, "model", reply)
    return reply


def quiz_question(user_id: int) -> str:
    """Ask Gemini to fire a translation drill question."""
    return coach_reply(user_id, QUIZ_PROMPT)
