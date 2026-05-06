#!/usr/bin/env python3
"""
Professional AI Translator Telegram Bot
Supports text and voice translation between all world languages.
Primary languages: Arabic, English, Russian
"""

import io
import os
import re
import logging
from datetime import datetime
from openai import OpenAI
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
OPENAI_BASE_URL = os.environ["AI_INTEGRATIONS_OPENAI_BASE_URL"]
OPENAI_API_KEY = os.environ["AI_INTEGRATIONS_OPENAI_API_KEY"]

client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)

# Per-user state
user_language_prefs: dict[int, str] = {}
user_history: dict[int, list[dict]] = {}
# Stores last source text for re-translation via inline buttons
# Value: {"text": str, "clean": bool}
# clean=True  → already extracted text (explicit regex / voice) → use translate_text
# clean=False → raw casual message (may contain intent words) → use translate_smart_forced
user_last_source: dict[int, dict] = {}

MAX_HISTORY = 5

QUICK_LANGS = [
    ("🇸🇦", "Arabic"),
    ("🇬🇧", "English"),
    ("🇷🇺", "Russian"),
]


def quick_translate_keyboard() -> InlineKeyboardMarkup:
    """Three flag buttons for instant re-translation."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(f"{flag} {lang}", callback_data=f"rt:{lang}")
        for flag, lang in QUICK_LANGS
    ]])

# ---------------------------------------------------------------------------
# Multilingual UI strings
# ---------------------------------------------------------------------------

START_TEXT = {
    "ar": """
👋 *مرحباً بك في المترجم الذكي!*

أنا مساعدك المهني للترجمة، مدعوم بالذكاء الاصطناعي.

*ترجمة نصية — حدد اللغة المستهدفة:*
• `إلى الإنجليزية: مرحبا`
• `To Russian: كيف حالك`
• `На арабский: Good morning`

*أو أرسل أي نص* وسأكتشف لغته تلقائياً وأترجمه.

*رسائل صوتية:*
أرسل رسالة صوتية بأي لغة — سأفهمها وأترجمها فوراً.

*تعيين لغة افتراضية:*
استخدم /language لتعيين لغتك المفضلة مرة واحدة فقط.

اكتب /help للتعليمات الكاملة.
""",
    "ru": """
👋 *Добро пожаловать в AI Переводчик!*

Я ваш профессиональный переводческий помощник на базе ИИ.

*Текстовый перевод — укажите целевой язык:*
• `На русский: Hello`
• `To English: مرحبا`
• `إلى العربية: Доброе утро`

*Или просто отправьте любой текст* — я определю язык и переведу автоматически.

*Голосовые сообщения:*
Отправьте голосовое сообщение на любом языке — я транскрибирую и переведу его.

*Установить язык по умолчанию:*
Используйте /language, чтобы один раз выбрать предпочтительный язык.

Напишите /help для полных инструкций.
""",
    "en": """
👋 *Welcome to AI Professional Translator!*

I'm your professional translation assistant powered by AI.

*Text — specify a target language:*
• `To English: مرحبا`
• `إلى العربية: Hello`
• `На русский: Good morning`

*Or just send any text* and I'll auto-detect the language and translate it.

*Voice messages:*
Send a voice message in any language — I'll transcribe and translate it instantly.

*Set a default language:*
Use /language once and I'll always translate to your preferred language.

Type /help for full instructions.
""",
}

HELP_TEXT = {
    "ar": """
🌐 *المترجم الذكي — دليل الاستخدام*

*ترجمة نصية مع تحديد اللغة:*
• `إلى الإنجليزية: مرحبا`
• `إلى الروسية: كيف حالك`
• `To Spanish: أهلاً وسهلاً`
• `На арабский: Good morning`

*ترجمة تلقائية:*
أرسل أي نص وسأكتشف لغته وأترجمه تلقائياً.
• النص غير الإنجليزي → يُترجم إلى الإنجليزية
• النص الإنجليزي → يُترجم إلى العربية

*رسائل صوتية:*
أرسل رسالة صوتية بأي لغة، وسأفهمها وأترجمها فوراً.

*الأوامر:*
• /language — تعيين لغة الترجمة الافتراضية
• /history — آخر ٥ ترجمات
• /help — هذه الرسالة
• /start — رسالة الترحيب

*اللغات المدعومة:* العربية 🇸🇦 · الإنجليزية 🇬🇧 · الروسية 🇷🇺 وأكثر من ١٠٠ لغة أخرى.
""",
    "ru": """
🌐 *AI Переводчик — Инструкция*

*Перевод с указанием языка:*
• `На русский: Hello`
• `На английский: مرحبا`
• `To Spanish: Доброе утро`
• `إلى العربية: Привет`

*Автоматический перевод:*
Просто отправьте любой текст — язык определится автоматически.
• Не английский → переводится на английский
• Английский → переводится на арабский

*Голосовые сообщения:*
Отправьте голосовое сообщение на любом языке — я транскрибирую и переведу.

*Команды:*
• /language — установить язык по умолчанию
• /history — последние 5 переводов
• /help — эта инструкция
• /start — приветственное сообщение

*Поддерживаемые языки:* Арабский 🇸🇦 · Английский 🇬🇧 · Русский 🇷🇺 и более 100 других языков.
""",
    "en": """
🌐 *AI Professional Translator — Guide*

*Text with a target language:*
• `To English: مرحبا`
• `إلى العربية: Hello world`
• `На русский: Good morning`
• `To Spanish: こんにちは`

*Auto-detect:*
Send any text — I detect the language and translate automatically.
• Non-English → translated to English
• English → translated to Arabic

*Voice messages:*
Send a voice message in any language — I'll transcribe and translate it.

*Commands:*
• /language — set your preferred language
• /history — your last 5 translations
• /help — this guide
• /start — welcome message

*Supported languages:* Arabic 🇸🇦 · English 🇬🇧 · Russian 🇷🇺 and 100+ more.
""",
}

LANGUAGE_HELP_TEXT = {
    "ar": """
🌐 *تعيين لغة الترجمة الافتراضية*

استخدم /language لتعيين لغتك المفضلة مرة واحدة فقط، ولن تحتاج إلى كتابتها في كل مرة.

*أمثلة:*
• `/language Russian` — ترجم دائماً إلى الروسية
• `/language English` — ترجم دائماً إلى الإنجليزية
• `/language Arabic` — ترجم دائماً إلى العربية
• `/language Spanish` — ترجم دائماً إلى الإسبانية
• `/language auto` — العودة إلى الاكتشاف التلقائي

يمكنك دائماً التجاوز بكتابة اللغة صراحةً:
• `إلى الإسبانية: مرحبا`
• `To French: كيف حالك`
""",
    "ru": """
🌐 *Установить язык по умолчанию*

Используйте /language, чтобы один раз выбрать предпочтительный язык.

*Примеры:*
• `/language Russian` — всегда переводить на русский
• `/language English` — всегда переводить на английский
• `/language Arabic` — всегда переводить на арабский
• `/language Spanish` — всегда переводить на испанский
• `/language auto` — вернуться к автоматическому определению

Вы всегда можете переопределить, указав язык явно:
• `На испанский: Привет`
• `To French: Доброе утро`
""",
    "en": """
🌐 *Set Your Default Language*

Use /language to set your preferred translation target once — no need to type it every time.

*Examples:*
• `/language Russian` — always translate to Russian
• `/language English` — always translate to English
• `/language Arabic` — always translate to Arabic
• `/language Spanish` — always translate to Spanish
• `/language auto` — clear preference and return to auto-detect

You can always override by typing the language explicitly:
• `To Spanish: مرحبا`
• `На русский: Hello`
""",
}

ERROR_MESSAGES = {
    "ar": {
        "general": "عذراً، حدث خطأ أثناء المعالجة. الرجاء المحاولة مرة أخرى.",
        "voice": "عذراً، لم أتمكن من معالجة رسالتك الصوتية. يرجى التحدث بوضوح والمحاولة مجدداً.",
        "no_transcript": "لم أتمكن من فهم الرسالة الصوتية. يرجى التحدث بصوت واضح والمحاولة مرة أخرى.",
        "no_history": "لا توجد ترجمات سابقة في هذه الجلسة بعد.",
    },
    "ru": {
        "general": "Произошла ошибка при обработке. Пожалуйста, попробуйте ещё раз.",
        "voice": "Не удалось обработать голосовое сообщение. Говорите чётко и попробуйте снова.",
        "no_transcript": "Не удалось распознать голосовое сообщение. Говорите чётко и попробуйте снова.",
        "no_history": "В этой сессии переводов ещё нет.",
    },
    "en": {
        "general": "Sorry, something went wrong. Please try again.",
        "voice": "Sorry, I couldn't process your voice message. Please speak clearly and try again.",
        "no_transcript": "Couldn't transcribe the voice message. Please speak clearly and try again.",
        "no_history": "No translations yet in this session.",
    },
}

# ---------------------------------------------------------------------------
# Target language patterns
# ---------------------------------------------------------------------------

TARGET_LANGUAGE_PATTERNS = [
    # English: "To English:", "translate to Spanish:", "Translate to French:"
    r"^(?:translate\s+)?to\s+([a-zA-Z\u0600-\u06FF\u0400-\u04FF]+(?:\s+[a-zA-Z\u0600-\u06FF\u0400-\u04FF]+)?)[\s:：]+(.+)$",
    # Arabic: "إلى العربية:", "إلى الروسية:"
    r"^إلى\s+([\u0600-\u06FF\s]+?)[\s:：]+(.+)$",
    # Russian: "На русский:", "На английский:", "на арабский:"
    r"^[Нн]а\s+([\u0400-\u04FF\s]+?)[\s:：]+(.+)$",
]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_lang(update: Update) -> str:
    """Return 'ar', 'ru', or 'en' based on Telegram user language setting."""
    code = (update.effective_user.language_code or "en").split("-")[0].lower()
    if code == "ar":
        return "ar"
    if code == "ru":
        return "ru"
    return "en"


def get_user_id(update: Update) -> int:
    return update.effective_user.id


def parse_translation_request(text: str):
    """
    Extract an explicit target language and the source text.
    Returns (target_language_or_None, text_to_translate).
    """
    text = text.strip()
    for pattern in TARGET_LANGUAGE_PATTERNS:
        match = re.match(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            lang = match.group(1).strip()
            content = match.group(2).strip()
            if content:
                return lang, content
    return None, text


def save_history(user_id: int, source: str, translation: str, target_lang: str) -> None:
    """Save a translation to the user's history (max MAX_HISTORY entries)."""
    if user_id not in user_history:
        user_history[user_id] = []
    user_history[user_id].insert(0, {
        "source": source[:120],
        "translation": translation,
        "target_lang": target_lang or "auto",
        "time": datetime.now().strftime("%H:%M"),
    })
    user_history[user_id] = user_history[user_id][:MAX_HISTORY]


# ---------------------------------------------------------------------------
# AI calls
# ---------------------------------------------------------------------------

def transcribe_audio(audio_bytes: bytes) -> str:
    """Transcribe OGG/Opus audio from Telegram using OpenAI Whisper."""
    buf = io.BytesIO(audio_bytes)
    buf.name = "voice.ogg"
    result = client.audio.transcriptions.create(
        model="whisper-1",
        file=buf,
        response_format="json",
    )
    return result.text.strip()


def translate_text(target_language: str | None, text: str) -> str:
    """
    Translate clean source text using OpenAI.
    Used when the source text is already extracted (explicit regex match or voice transcription).
    Output is always exactly two lines:
        Detected: <source language>
        <Target>: <translation>
    """
    if target_language:
        system_prompt = (
            "You are a silent professional translator.\n"
            "The user sends you a SOURCE TEXT.\n"
            "Output EXACTLY two lines — nothing else:\n\n"
            "Detected: [source language name in English]\n"
            f"{target_language}: [translation into {target_language}]\n\n"
            "Hard rules:\n"
            "• No preamble, explanation, or commentary.\n"
            "• Do not repeat the source text.\n"
            "• Do not add any extra lines.\n"
            "• The translation must be natural, accurate, and reader-ready."
        )
    else:
        system_prompt = (
            "You are a silent professional translator.\n"
            "The user sends you a SOURCE TEXT.\n"
            "1. Detect its language.\n"
            "2. If it is NOT English → translate to English.\n"
            "   If it IS English → translate to Arabic.\n"
            "Output EXACTLY two lines — nothing else:\n\n"
            "Detected: [source language name in English]\n"
            "[target language name in English]: [translation]\n\n"
            "Hard rules:\n"
            "• No preamble, explanation, or commentary.\n"
            "• Do not repeat the source text.\n"
            "• Do not add any extra lines.\n"
            "• The translation must be natural, accurate, and reader-ready."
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


def translate_smart(user_pref_lang: str | None, raw_message: str) -> str:
    """
    Smart intent-aware translation for casual natural language messages.
    Understands phrasing like:
      Arabic:  "مرحبا ترجمها روسي", "كيف حالك بالانجليزي", "قولها بالروسي"
      English: "Say this in French: Hello", "how do you say good morning in Arabic"
      Russian: "переведи на арабский: доброе утро", "Как это по-английски"
    Extracts the actual text to translate, infers the target language, and translates —
    all in a single LLM call.
    """
    if user_pref_lang:
        fallback_rule = (
            f"The user's preferred target language is {user_pref_lang}. "
            f"If no specific target language is mentioned in the message, translate to {user_pref_lang}."
        )
    else:
        fallback_rule = (
            "The user has no preferred language. "
            "If no target language is mentioned, translate non-English text to English "
            "and English text to Arabic."
        )

    system_prompt = f"""You are a smart professional translation assistant inside a Telegram bot.

{fallback_rule}

The user's message may be one of two types:

TYPE A — Casual translation request (instruction mixed with text):
The user asks you to translate something using natural phrasing.
Examples:
  "مرحبا ترجمها روسي"           →  translate "مرحبا" to Russian
  "كيف حالك بالانجليزي"          →  translate "كيف حالك" to English
  "قولها بالروسي: صباح الخير"    →  translate "صباح الخير" to Russian
  "ترجم للعربي: Good morning"    →  translate "Good morning" to Arabic
  "ترجمها عربي"                  →  translate the embedded text to Arabic
  "Say this in French: Hello"    →  translate "Hello" to French
  "How do you say good morning in Arabic"  →  translate "good morning" to Arabic
  "переведи на арабский: спасибо"  →  translate "спасибо" to Arabic
  "Как это будет по-английски: доброе утро"  →  translate "доброе утро" to English
  "Как по-русски hello"          →  translate "hello" to Russian

In this case:
  1. Strip all instruction words (ترجمها، قولها، بالـ، translate، say in، переведи، как по-X, etc.)
  2. Extract the actual source text the user wants translated
  3. Identify the target language from the phrasing

TYPE B — Plain text (no instruction):
The user just sends text with no translation instruction.
Apply the fallback rule above.

Output EXACTLY two lines — nothing else:
Detected: [source language name in English]
[target language name in English]: [translated text]

Hard rules:
• No preamble, explanation, or commentary.
• Never include instruction words (ترجمها, translate, say in, etc.) in the output.
• Never repeat the raw original message.
• Only the two lines above — nothing more, nothing less.
• The translation must be natural, accurate, and final."""

    response = client.chat.completions.create(
        model="gpt-5-mini",
        max_completion_tokens=2048,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": raw_message},
        ],
    )
    return response.choices[0].message.content.strip()


def translate_smart_forced(target_lang: str, raw_message: str) -> str:
    """
    Re-translate a raw/casual message to a forced target language.
    Strips any intent/instruction words from the original message and translates
    only the meaningful content. Used for inline button re-translation.
    """
    system_prompt = (
        f"You are a silent professional translator.\n"
        f"The user previously sent a message that may contain casual translation instruction words "
        f"(e.g. ترجمها، قولها، بالإنجليزي، translate، say in، переведи, etc.).\n"
        f"Your job:\n"
        f"1. Extract ONLY the meaningful content — strip all instruction words.\n"
        f"2. Translate that content into {target_lang}.\n\n"
        f"Output EXACTLY two lines — nothing else:\n"
        f"Detected: [source language name in English]\n"
        f"{target_lang}: [translation]\n\n"
        f"Hard rules:\n"
        f"• No preamble, explanation, or commentary.\n"
        f"• Never include instruction words in the output.\n"
        f"• Only the two lines above."
    )
    response = client.chat.completions.create(
        model="gpt-5-mini",
        max_completion_tokens=2048,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": raw_message},
        ],
    )
    return response.choices[0].message.content.strip()


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update)
    await update.message.reply_text(START_TEXT[lang], parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update)
    await update.message.reply_text(HELP_TEXT[lang], parse_mode="Markdown")


async def language_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = get_user_id(update)
    lang = get_lang(update)

    if not context.args:
        current = user_language_prefs.get(user_id)
        if current:
            if lang == "ar":
                note = f"\n\n🔹 لغتك الافتراضية الحالية: *{current}*"
            elif lang == "ru":
                note = f"\n\n🔹 Ваш текущий язык: *{current}*"
            else:
                note = f"\n\n🔹 Your current preference: *{current}*"
        else:
            if lang == "ar":
                note = "\n\n🔹 لم تُعيَّن لغة افتراضية — يعمل الاكتشاف التلقائي."
            elif lang == "ru":
                note = "\n\n🔹 Язык не установлен — используется автоопределение."
            else:
                note = "\n\n🔹 No preference set — using auto-detect."
        await update.message.reply_text(LANGUAGE_HELP_TEXT[lang] + note, parse_mode="Markdown")
        return

    chosen = " ".join(context.args).strip()

    if chosen.lower() == "auto":
        user_language_prefs.pop(user_id, None)
        msgs = {
            "ar": "✅ تم مسح اللغة الافتراضية. سأكتشف أفضل لغة للترجمة تلقائياً.",
            "ru": "✅ Настройка языка сброшена. Буду определять язык автоматически.",
            "en": "✅ Language preference cleared. I'll auto-detect the best translation for each message.",
        }
        await update.message.reply_text(msgs[lang])
        logger.info(f"User {user_id} cleared language preference")
        return

    user_language_prefs[user_id] = chosen
    logger.info(f"User {user_id} set language to: {chosen}")

    msgs = {
        "ar": f"✅ تم تعيين *{chosen}* كلغة ترجمة افتراضية.\n\nسيتم ترجمة جميع رسائلك إلى {chosen} الآن.\nيمكنك دائماً التجاوز بكتابة اللغة صراحةً.",
        "ru": f"✅ Язык по умолчанию установлен: *{chosen}*.\n\nВсе ваши сообщения будут переводиться на {chosen}.\nВы всегда можете указать другой язык явно.",
        "en": f"✅ Default language set to *{chosen}*.\n\nAll your messages will now be translated to {chosen}.\nYou can still override anytime by writing `To English:` or `إلى العربية:` first.",
    }
    await update.message.reply_text(msgs[lang], parse_mode="Markdown")


async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = get_user_id(update)
    lang = get_lang(update)
    history = user_history.get(user_id, [])

    if not history:
        await update.message.reply_text(ERROR_MESSAGES[lang]["no_history"])
        return

    if lang == "ar":
        header = f"📋 *آخر {len(history)} ترجمات:*\n"
    elif lang == "ru":
        header = f"📋 *Последние {len(history)} переводов:*\n"
    else:
        header = f"📋 *Your last {len(history)} translations:*\n"

    lines = [header]
    for i, entry in enumerate(history, 1):
        lines.append(
            f"\n*{i}.* `{entry['time']}` → {entry['target_lang']}\n"
            f"_{entry['source']}_\n"
            f"{entry['translation']}"
        )

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


# ---------------------------------------------------------------------------
# Message handlers
# ---------------------------------------------------------------------------

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_text = update.message.text.strip()
    if not user_text:
        return

    lang = get_lang(update)
    user_id = get_user_id(update)

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    try:
        explicit_target, text_to_translate = parse_translation_request(user_text)

        if explicit_target:
            # Structured request: "To English: مرحبا" — source text already extracted
            translation = translate_text(explicit_target, text_to_translate)
            save_history(user_id, text_to_translate, translation, explicit_target)
            user_last_source[user_id] = {"text": text_to_translate, "clean": True}
        else:
            # Casual or plain text: let AI detect intent, extract text, and translate
            user_pref = user_language_prefs.get(user_id)
            translation = translate_smart(user_pref, user_text)
            save_history(user_id, user_text, translation, user_pref)
            user_last_source[user_id] = {"text": user_text, "clean": False}

        await update.message.reply_text(translation, reply_markup=quick_translate_keyboard())

    except Exception as e:
        logger.error(f"Translation error for user {user_id}: {e}")
        await update.message.reply_text(ERROR_MESSAGES[lang]["general"])


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update)
    user_id = get_user_id(update)

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    try:
        tg_file = await context.bot.get_file(update.message.voice.file_id)
        audio_bytes = bytes(await tg_file.download_as_bytearray())

        transcribed = transcribe_audio(audio_bytes)

        if not transcribed:
            await update.message.reply_text(ERROR_MESSAGES[lang]["no_transcript"])
            return

        logger.info(f"Voice transcribed for user {user_id}: {transcribed!r}")

        target_language = user_language_prefs.get(user_id)
        translation = translate_text(target_language, transcribed)
        save_history(user_id, transcribed, translation, target_language)
        user_last_source[user_id] = {"text": transcribed, "clean": True}

        reply = f"🎙 {transcribed}\n\n{translation}"
        await update.message.reply_text(reply, reply_markup=quick_translate_keyboard())

    except Exception as e:
        logger.error(f"Voice error for user {user_id}: {e}")
        await update.message.reply_text(ERROR_MESSAGES[lang]["voice"])


async def handle_callback_query(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle inline button taps — re-translate last source into the tapped language."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    lang = (query.from_user.language_code or "en").split("-")[0].lower()
    if lang not in ("ar", "ru"):
        lang = "en"

    if not query.data or not query.data.startswith("rt:"):
        return

    target_lang = query.data[3:]  # e.g. "Arabic", "English", "Russian"
    stored = user_last_source.get(user_id)

    if not stored:
        no_source = {
            "ar": "لا يوجد نص سابق للترجمة. أرسل رسالة أولاً.",
            "ru": "Нет предыдущего текста для перевода. Сначала отправьте сообщение.",
            "en": "No previous text to translate. Send a message first.",
        }
        await query.answer(no_source[lang], show_alert=True)
        return

    try:
        source_text = stored["text"]
        is_clean = stored["clean"]

        if is_clean:
            translation = translate_text(target_lang, source_text)
        else:
            translation = translate_smart_forced(target_lang, source_text)

        save_history(user_id, source_text, translation, target_lang)

        # If this was a voice message reply, preserve the transcription header
        original_text = query.message.text or ""
        if original_text.startswith("🎙"):
            first_line = original_text.split("\n")[0]
            new_text = f"{first_line}\n\n{translation}"
        else:
            new_text = translation

        await query.edit_message_text(new_text, reply_markup=quick_translate_keyboard())

    except Exception as e:
        logger.error(f"Callback re-translation error for user {user_id}: {e}")
        err = {
            "ar": "حدث خطأ. الرجاء المحاولة مجدداً.",
            "ru": "Произошла ошибка. Попробуйте снова.",
            "en": "Something went wrong. Please try again.",
        }
        await query.answer(err[lang], show_alert=True)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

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
    app.add_handler(CommandHandler("history", history_command))
    app.add_handler(CallbackQueryHandler(handle_callback_query, pattern=r"^rt:"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))

    logger.info("Bot is running. Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
