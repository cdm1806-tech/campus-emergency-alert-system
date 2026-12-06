import asyncio
import json
import os
import re
from datetime import datetime

from google import genai
from google.genai import types
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# Tried in order: if the first fails (quota, model gone), the next one is used.
MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
HISTORY_FILE = "telegram_history.json"
NOTES_FILE = "notes.json"
MAX_MESSAGES = 6  # fewer saved messages = fewer tokens per request

gemini_key = os.environ.get("GEMINI_API_KEY")
telegram_token = os.environ.get("TELEGRAM_BOT_TOKEN")
allowed_id = os.environ.get("ALLOWED_USER_ID")
if not gemini_key or not telegram_token:
    raise SystemExit("Set GEMINI_API_KEY and TELEGRAM_BOT_TOKEN first.")

client = genai.Client(api_key=gemini_key)


# ---------- saving and loading ----------
def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


histories = load_json(HISTORY_FILE)
notes = load_json(NOTES_FILE)


def to_contents(messages):
    return [
        types.Content(role=m["role"], parts=[types.Part(text=m["text"])])
        for m in messages
    ]


# ---------- simple rules (no quota used) ----------
def local_reply(message):
    words = re.findall(r"[a-z']+", message.lower())
    if len(words) > 6:
        return None
    if {"hello", "hi", "hey"} & set(words):
        return "Hey! How can I help?"
    if "time" in words:
        return "It's " + datetime.now().strftime("%H:%M") + "."
    if "date" in words or "today" in words:
        return "Today is " + datetime.now().strftime("%A, %d %B %Y") + "."
    return None


# ---------- Gemini ----------
def make_chat(model, messages):
    now = datetime.now().strftime("%A, %d %B %Y, %H:%M")
    return client.chats.create(
        model=model,
        history=to_contents(messages),
        config=types.GenerateContentConfig(
            system_instruction=(
                f"You are a friendly, smart assistant. The current date and time is {now}. "
                "Keep answers short and clear, use simple language, and give a small "
                "code example when it helps. If you are not sure, say so."
            ),
            temperature=0.7,
        ),
    )


# ---------- access control ----------
def is_allowed(update: Update):
    user = update.effective_user
    return bool(allowed_id) and user is not None and str(user.id) == allowed_id


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Your Telegram user ID is: {update.effective_user.id}")


async def deny(update: Update):
    if allowed_id:
        await update.message.reply_text("This is a private bot.")
    else:
        await update.message.reply_text("Not set up yet. Send /myid, then set ALLOWED_USER_ID.")


# ---------- commands ----------
HELP_TEXT = (
    "Here's what I can do:\n"
    "- Chat about anything (AI answers)\n"
    "- Say hello, or ask the time or date (instant)\n"
    "/note <text> - save a note\n"
    "/notes - show your notes\n"
    "/delnote <number> - delete one note\n"
    "/clearnotes - delete all notes\n"
    "/reset - clear my memory of our chat\n"
    "/status - show my settings\n"
    "/help - show this list"
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return await deny(update)
    await update.message.reply_text("Hey! Send me a message and I'll reply. Use /help to see what I can do.")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return await deny(update)
    await update.message.reply_text(HELP_TEXT)


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return await deny(update)
    key = str(update.effective_chat.id)
    await update.message.reply_text(
        "Status:\n"
        f"- Models (in order): {', '.join(MODELS)}\n"
        f"- Locked to one user: {'yes' if allowed_id else 'no'}\n"
        f"- Saved chat messages: {len(histories.get(key, []))} (keeps {MAX_MESSAGES})\n"
        f"- Notes saved: {len(notes.get(key, []))}"
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return await deny(update)
    histories.pop(str(update.effective_chat.id), None)
    save_json(HISTORY_FILE, histories)
    await update.message.reply_text("Memory cleared.")


async def note(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return await deny(update)
    text = " ".join(context.args).strip()
    if not text:
        await update.message.reply_text("Usage: /note buy airtime")
        return
    key = str(update.effective_chat.id)
    notes.setdefault(key, []).append(
        {"text": text, "time": datetime.now().strftime("%d %b %H:%M")}
    )
    save_json(NOTES_FILE, notes)
    await update.message.reply_text(f"Saved as note {len(notes[key])}.")


async def show_notes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return await deny(update)
    items = notes.get(str(update.effective_chat.id), [])
    if not items:
        await update.message.reply_text("No notes yet. Try /note buy airtime")
        return
    lines = [f"{i}. {n['text']}  ({n['time']})" for i, n in enumerate(items, start=1)]
    await update.message.reply_text("\n".join(lines)[:4000])


async def delnote(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return await deny(update)
    key = str(update.effective_chat.id)
    items = notes.get(key, [])
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Usage: /delnote 2 (see numbers with /notes)")
        return
    number = int(context.args[0])
    if number < 1 or number > len(items):
        await update.message.reply_text("There's no note with that number.")
        return
    removed = items.pop(number - 1)
    save_json(NOTES_FILE, notes)
    await update.message.reply_text(f"Deleted: {removed['text']}")


async def clearnotes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return await deny(update)
    notes.pop(str(update.effective_chat.id), None)
    save_json(NOTES_FILE, notes)
    await update.message.reply_text("All notes deleted.")


# ---------- normal messages ----------
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return await deny(update)

    text = update.message.text
    quick = local_reply(text)
    if quick:
        await update.message.reply_text(quick)
        return

    key = str(update.effective_chat.id)
    history = histories.get(key, [])[-MAX_MESSAGES:]

    reply = None
    hit_quota = False
    last_error = None

    for model in MODELS:
        try:
            chat = make_chat(model, history)
            response = await asyncio.to_thread(chat.send_message, text)
            reply = response.text or "(no answer came back)"
            break
        except Exception as error:
            last_error = error
            if "429" in str(error) or "RESOURCE_EXHAUSTED" in str(error):
                hit_quota = True

    if reply is None:
        if hit_quota:
            await update.message.reply_text(
                "My AI brain has hit its free limit for now. "
                "I can still answer hello, the time, the date, and your notes. "
                "If it's the per-minute limit, wait a minute. "
                "The daily limit resets around 11:00 AM Nairobi time."
            )
        else:
            await update.message.reply_text(f"Sorry, something went wrong: {last_error}"[:4000])
        return

    messages = histories.setdefault(key, [])
    messages.append({"role": "user", "text": text})
    messages.append({"role": "model", "text": reply})
    histories[key] = messages[-MAX_MESSAGES:]
    save_json(HISTORY_FILE, histories)

    await update.message.reply_text(reply[:4000])


def main():
    app = ApplicationBuilder().token(telegram_token).build()
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("note", note))
    app.add_handler(CommandHandler("notes", show_notes))
    app.add_handler(CommandHandler("delnote", delnote))
    app.add_handler(CommandHandler("clearnotes", clearnotes))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    mode = "locked to one user" if allowed_id else "SETUP MODE: send /myid"
    print(f"Telegram bot running (version 12, {mode}). Press Ctrl+C to stop.")
    app.run_polling()


if __name__ == "__main__":
    main()