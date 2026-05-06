# AI Translator Telegram Bot

A professional AI-powered Telegram bot that translates between all world languages using OpenAI.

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
- Regex-based parser handles Arabic (`إلى`), Russian (`На`), and English (`To`) target-language prefixes before falling back to auto-detect
- Auto-detect mode: non-English → translate to English; English → translate to Arabic
- `gpt-5-mini` model used for cost-effective, high-quality translation at volume
- Extended HTTPX timeouts (30s) to handle Replit network latency to Telegram API

## Product

- `/start` — welcome message with usage examples
- `/help` — full instructions with supported language examples
- Explicit target: `To English: مرحبا` / `إلى العربية: Hello` / `На русский: Good morning`
- Auto-detect: send any text, bot detects language and translates intelligently
- Supports 100+ world languages; primary: Arabic, English, Russian

## User preferences

- Keep code simple and production-ready in a single file
- Use python-telegram-bot + OpenAI
- Professional clean reply format

## Gotchas

- Bot runs as a console workflow ("Telegram Translator Bot"), not a web server — no port needed
- Restart the workflow after any code changes to `bot/translator.py`
- `AI_INTEGRATIONS_OPENAI_API_KEY` is a proxy dummy key — do not replace it

## Pointers

- See the `pnpm-workspace` skill for workspace structure details
