# 🇬🇧 English Coach Bot

![tests](https://github.com/eliasfonseca94/english-coach-bot/actions/workflows/tests.yml/badge.svg)

A Telegram bot that lets you practice English by chatting about **anything** — and corrects your mistakes in real time, with short explanations in Spanish.

Built for Spanish speakers preparing for IELTS, powered by Google Gemini (free tier). Runs at **$0/month**.

<!-- TODO: add a screenshot or GIF of the bot in action -->

## ✨ Features

- Chat about any topic and get instant, contextual English corrections
- **Persistent memory** — conversations survive restarts (SQLite)
- **/quiz** — translation drill mode targeting common Spanish-speaker mistakes
- **/stats** — track your practice streak, days and message volume
- **/reset** — wipe your history for a fresh start
- **User whitelist** — keep strangers off your free-tier quota
- Long replies split automatically (Telegram's 4096-char limit)
- Automatic retry with exponential backoff on transient API errors
- Per-user throttling to stay safely inside the free tier

## 🏗️ Architecture

```
english_bot.py   → Telegram layer (handlers, throttle, whitelist, splitting)
coach.py         → Gemini integration + coaching logic (google-genai SDK)
database.py      → SQLite persistence (framework-agnostic storage)
tests/           → pytest suite (17 tests, runs in CI on every push)
```

The Telegram layer, the AI logic and the storage are fully decoupled —
the storage layer doesn't know Gemini exists, and the "brain" (`coach.py`)
could be reused for a web or WhatsApp version without changes.

## 🛠️ Tech Stack

- **Python 3.10+**
- [python-telegram-bot](https://python-telegram-bot.org/) — Telegram Bot API
- [google-genai](https://googleapis.github.io/python-genai/) — current official Gemini SDK (gemini-2.5-flash, free tier)
- **SQLite** — zero-cost persistence
- **pytest + GitHub Actions** — tests run automatically on every push

## 🚀 Setup

1. **Clone the repo**
   ```bash
   git clone https://github.com/eliasfonseca94/english-coach-bot.git
   cd english-coach-bot
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure your keys**
   ```bash
   cp .env.example .env
   ```
   Then edit `.env` with:
   - Your Telegram bot token (from [@BotFather](https://t.me/BotFather))
   - Your Gemini API key (from [Google AI Studio](https://aistudio.google.com/apikey))
   - Your Telegram user ID (from [@userinfobot](https://t.me/userinfobot)) — recommended

4. **Run the tests** (optional but recommended)
   ```bash
   pytest
   ```

5. **Run it**
   ```bash
   python english_bot.py
   ```

6. Open Telegram, find your bot and send `/start` 🎉

## 💰 Cost breakdown

| Component | Cost |
|---|---|
| Gemini 2.5 Flash (free tier) | $0 |
| SQLite (local file) | $0 |
| Telegram Bot API | $0 |
| GitHub Actions (public repo) | $0 |
| **Total** | **$0/month** |

The 20-message history window keeps every request small, and the whitelist +
throttle protect the quota, so normal daily practice never approaches the
free-tier limits.

## 🗺️ Roadmap

- [ ] Deploy to AWS Lambda + API Gateway (webhook mode, 24/7 for free)
- [ ] Mistake analytics — track which grammar points fail most over time
- [ ] Voice message support (speaking practice)
- [ ] Weekly progress report

## 📄 License

MIT
