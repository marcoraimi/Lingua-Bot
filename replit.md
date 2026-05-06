# AI Translator Telegram Bot

A professional AI-powered Telegram bot that translates between all world languages using OpenAI, with voice support and per-user preferences.

## Run & Operate

- `python bot/translator.py` — run the Telegram bot (managed via "Telegram Translator Bot" workflow)
- Required env secrets: `TELEGRAM_BOT_TOKEN`, `AI_INTEGRATIONS_OPENAI_BASE_URL`, `AI_INTEGRATIONS_OPENAI_API_KEY`

## Stack

- Python 3.11
- python-telegram-bot >= 21.0 (async polling)
- OpenAI SDK (via Replit AI Integrations proxy — no user API key needed)
- pnpm workspaces (Node 24, TypeScript 5.9) for the API server scaffold

## Where things live

- `bot/translator.py` — main bot entrypoint (all logic in one file)
- `bot/requirements.txt` — Python dependencies
- `artifacts/api-server/` — Express API server (scaffold, unused by bot)

## Architecture decisions

- Bot uses OpenAI via Replit AI Integrations (`AI_INTEGRATIONS_OPENAI_BASE_URL` + `AI_INTEGRATIONS_OPENAI_API_KEY`) — no user OpenAI key required
- Regex-based parser handles Arabic (`إلى`), Russian (`На`), and English (`To`) target-language prefixes before falling back to user preference then auto-detect
- Auto-detect mode: non-English → translate to English; English → translate to Arabic
- `gpt-5-mini` for translation, `whisper-1` for voice transcription
- Extended HTTPX timeouts (30s) to handle Replit network latency to Telegram API
- UI strings (start/help/errors) served in Arabic, English, or Russian based on Telegram user `language_code`
- Per-user state (`user_language_prefs`, `user_history`) held in-memory; resets on bot restart

## Product

- `/start` — multilingual welcome (Arabic/English/Russian auto-detected)
- `/help` — full multilingual usage guide
- `/language [name|auto]` — set or clear preferred target language per user
- `/history` — last 5 translations in the session
- Text translation: explicit target (`To English: مرحبا`) or auto-detect
- Voice translation: Whisper transcription → same translation pipeline
- All output is a strict two-line format: `Detected: X` / `Language: translation`

## User preferences

- Keep code simple and production-ready in a single file
- Use python-telegram-bot + OpenAI
- Professional clean reply format
- UI in Arabic, English, Russian based on user's Telegram language setting

## Gotchas

- Bot runs as a console workflow ("Telegram Translator Bot"), not a web server — no port needed
- Restart the workflow after any code changes to `bot/translator.py`
- `AI_INTEGRATIONS_OPENAI_API_KEY` is a proxy dummy key — do not replace it
- On restart, a brief "Conflict" error appears in logs while the old instance exits — this is normal and self-resolving

## Pointers

- See the `pnpm-workspace` skill for workspace structure details
