#!/usr/bin/env python3
"""
Professional AI Translator Telegram Bot
Supports text and voice translation between all world languages with auto-detection.
Primary languages: Arabic, English, Russian
"""

import io
import os
import re
import logging
from openai import OpenAI
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
OPENAI_BASE_URL = os.environ["AI_INTEGRATIONS_OPENAI_BASE_URL"]
OPENAI_API_KEY = os.environ["AI_INTEGRATIONS_OPENAI_API_KEY"]

client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)

# Per-user preferred target language. Key: Telegram user_id, Value: language name string.
user_language_prefs: dict[int, str] = {}

TARGET_LANGUAGE_PATTERNS = [
    # English: "To English:", "translate to Spanish:"
    (r"^(?:translate\s+)?to\s+([a-zA-Z\u0600-\u06FF\u0400-\u04FF\u4e00-\u9fff]+(?:\s+[a-zA-Z\u0600-\u06FF\u0400-\u04FF]+)*)[\s:]+(.+)$", ""),
    # Arabic: "إلى العربية:", "إلى الإنجليزية:"
    (r"^إلى\s+([\u0600-\u06FF\s]+?)[\s:]+(.+)$", ""),
    # Russian: "На русский:", "На английский:"
    (r"^[Нн]а\s+([\u0400-\u04FF\s]+?)[\s:]+(.+)$", ""),
]

LANGUAGE_HELP_TEXT = """
🌐 *Set Your Preferred Language*

Use /language to set a default translation target — so you never have to type the language every time.

*Examples:*
• `/language Russian` — always translate to Russian
• `/language English` — always translate to English
• `/language Arabic` — always translate to Arabic
• `/language Spanish` — always translate to Spanish
• `/language French` — always translate to French

Supports any world language name.

*Override anytime* by specifying the language explicitly:
• `To Spanish: مرحبا`
• `إلى العربية: Hello`
• `На русский: Good morning`

To clear your preference and return to auto-detect, use:
• `/language auto`
"""

HELP_TEXT = """
🌐 *AI Professional Translator*

I translate text and voice messages between all world languages using advanced AI.

*Text — specify a target language:*
• `To English: مرحبا`
• `إلى العربية: Hello world`
• `На русский: Good morning`
• `To Spanish: こんにちは`

*Text — auto-detect:*
Just send any text and I'll detect the language and translate intelligently.

*Voice messages:*
Send a voice message in any language — I'll transcribe it and translate it automatically.

*Set a default language:*
Use /language to set your preferred translation language once, and the bot will always use it.

*Primary languages:* Arabic 🇸🇦 · English 🇬🇧 · Russian 🇷🇺
*Also supports:* Spanish, French, German, Chinese, Japanese, Korean, Italian, Portuguese, Turkish, Hindi, and 100+ more.

/language — Set preferred language
/help — Show this message
/start — Welcome message
"""

START_TEXT = """
👋 *Welcome to AI Professional Translator!*

I'm your professional translation assistant powered by AI.

*Send text* with a target language:
• `To English: مرحبا`
• `إلى العربية: Hello`
• `На русский: Good morning`

Or just send any text and I'll auto-detect and translate it.

*Send a voice message* in any language — I'll transcribe and translate it for you.

*Set a default language* once with /language — so you never have to type it again.

Type /help for full instructions.
"""


def get_user_id(update: Update) -> int:
    return update.effective_user.id


def parse_translation_request(text: str):
    """
    Parse a message to extract an explicit target language and the text to translate.
    Returns (target_language, text_to_translate).
    target_language is None if no explicit target was found.
    """
    text = text.strip()

    for pattern, _ in TARGET_LANGUAGE_PATTERNS:
        match = re.match(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            lang_part = match.group(1).strip()
            content = match.group(2).strip()
            if content:
                return lang_part, content

    return None, text


def transcribe_audio(audio_bytes: bytes) -> str:
    """
    Transcribe audio using OpenAI Whisper.
    Telegram voice messages are OGG/Opus format, supported natively by Whisper.
    """
    audio_buffer = io.BytesIO(audio_bytes)
    audio_buffer.name = "voice.ogg"

    result = client.audio.transcriptions.create(
        model="whisper-1",
        file=audio_buffer,
        response_format="json",
    )
    return result.text.strip()


def translate_text(target_language, text: str) -> str:
    """
    Translate text using OpenAI.
    - If target_language is set: translate to that language.
    - If None: auto-detect; non-English → English, English → Arabic.
    Always returns a clean two-line structured output.
    """
    if target_language:
        system_prompt = (
            "You are a silent professional translator. "
            "The user will give you a SOURCE TEXT. "
            "Your job is to output ONLY the following two lines — nothing else:\n\n"
            "Detected: [name of the source language]\n"
            f"{target_language}: [the translation into {target_language}]\n\n"
            "Rules you must never break:\n"
            "- Do NOT include any explanation, commentary, or preamble.\n"
            "- Do NOT repeat the source text.\n"
            "- Do NOT output anything other than the two lines above.\n"
            "- Do NOT include phrases like 'Here is', 'Translation:', 'Sure', 'Certainly'.\n"
            "- The translation must be natural, accurate, and final — ready to hand to a reader."
        )
    else:
        system_prompt = (
            "You are a silent professional translator. "
            "The user will give you a SOURCE TEXT. "
            "Detect the source language. "
            "If it is NOT English, translate it to English. "
            "If it IS English, translate it to Arabic. "
            "Output ONLY the following two lines — nothing else:\n\n"
            "Detected: [name of the source language]\n"
            "[target language name]: [the translation]\n\n"
            "Rules you must never break:\n"
            "- Do NOT include any explanation, commentary, or preamble.\n"
            "- Do NOT repeat the source text.\n"
            "- Do NOT output anything other than the two lines above.\n"
            "- Do NOT include phrases like 'Here is', 'Translation:', 'Sure', 'Certainly'.\n"
            "- The translation must be natural, accurate, and final — ready to hand to a reader."
        )

    response = client.chat.completions.create(
        model="gpt-5-mini",
        max_completion_tokens=2048,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
    )

    return response.choices[0].message.content.strip()


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(START_TEXT, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT, parse_mode="Markdown")


async def language_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = get_user_id(update)

    if not context.args:
        current = user_language_prefs.get(user_id)
        if current:
            note = f"\n\nYour current preference: *{current}*"
        else:
            note = "\n\nYou have no preference set — using auto-detect."
        await update.message.reply_text(LANGUAGE_HELP_TEXT + note, parse_mode="Markdown")
        return

    lang = " ".join(context.args).strip()

    if lang.lower() == "auto":
        user_language_prefs.pop(user_id, None)
        await update.message.reply_text(
            "✅ Preference cleared. I'll auto-detect the best translation language for each message."
        )
        logger.info(f"User {user_id} cleared language preference")
        return

    user_language_prefs[user_id] = lang
    logger.info(f"User {user_id} set language preference to: {lang}")
    await update.message.reply_text(
        f"✅ Default language set to *{lang}*.\n\n"
        f"All your messages will now be translated to {lang}. "
        f"You can still override anytime by writing `To English:` or `إلى العربية:` before your text.",
        parse_mode="Markdown"
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_text = update.message.text.strip()

    if not user_text:
        return

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action="typing"
    )

    try:
        explicit_target, text_to_translate = parse_translation_request(user_text)

        if explicit_target:
            target_language = explicit_target
        else:
            target_language = user_language_prefs.get(get_user_id(update))

        translation = translate_text(target_language, text_to_translate)
        await update.message.reply_text(translation)

    except Exception as e:
        logger.error(f"Translation error: {e}")
        await update.message.reply_text(
            "Sorry, an error occurred while processing your translation. Please try again."
        )


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action="typing"
    )

    try:
        voice = update.message.voice
        tg_file = await context.bot.get_file(voice.file_id)
        audio_bytes = await tg_file.download_as_bytearray()

        transcribed = transcribe_audio(bytes(audio_bytes))

        if not transcribed:
            await update.message.reply_text(
                "Could not transcribe the voice message. Please speak clearly and try again."
            )
            return

        logger.info(f"Transcribed voice: {transcribed!r}")

        target_language = user_language_prefs.get(get_user_id(update))
        translation = translate_text(target_language, transcribed)

        reply = f"🎙 {transcribed}\n\n{translation}"
        await update.message.reply_text(reply)

    except Exception as e:
        logger.error(f"Voice translation error: {e}")
        await update.message.reply_text(
            "Sorry, an error occurred while processing your voice message. Please try again."
        )


def main() -> None:
    logger.info("Starting AI Translator Bot...")

    from telegram.request import HTTPXRequest
    request = HTTPXRequest(
        connection_pool_size=8,
        connect_timeout=30.0,
        read_timeout=30.0,
        write_timeout=30.0,
        pool_timeout=30.0,
    )
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).request(request).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("language", language_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))

    logger.info("Bot is running. Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
