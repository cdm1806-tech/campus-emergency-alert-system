import json
import os
from datetime import datetime

from google import genai
from google.genai import types

MODEL = "gemini-3.5-flash-lite"
USE_SEARCH = True               # set to False if search gives errors
HISTORY_FILE = "chat_history.json"
MAX_MESSAGES = 40               # how much past chat to keep

api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    raise SystemExit("No key found. Set GEMINI_API_KEY and open a new PowerShell window.")

client = genai.Client(api_key=api_key)


def load_history():
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_history(messages):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(messages[-MAX_MESSAGES:], f, ensure_ascii=False, indent=2)


def to_contents(messages):
    return [
        types.Content(role=m["role"], parts=[types.Part(text=m["text"])])
        for m in messages
    ]


def make_chat(messages):
    now = datetime.now().strftime("%A, %d %B %Y, %H:%M")
    system_prompt = (
        "You are a friendly, smart assistant talking to Telvin, a student "
        f"learning programming. The current date and time is {now}. "
        "Keep answers short and clear, use simple language, and give a small "
        "code example when it helps. For current events or facts that may have "
        "changed, search the web. If you are not sure about something, say so "
        "instead of guessing."
    )
    tools = [types.Tool(google_search=types.GoogleSearch())] if USE_SEARCH else None
    return client.chats.create(
        model=MODEL,
        history=to_contents(messages),
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=tools,
            temperature=0.7,
        ),
    )


def get_reply(chat, messages, user_input):
    try:
        response = chat.send_message(user_input)
        reply = response.text or "(no answer came back)"
    except Exception as error:
        return f"Sorry, something went wrong: {error}"

    messages.append({"role": "user", "text": user_input})
    messages.append({"role": "model", "text": reply})
    save_history(messages)
    return reply


def main():
    messages = load_history()[-MAX_MESSAGES:]
    chat = make_chat(messages)
    print("AI chatbot ready (version 7). Type 'quit' to exit, '/reset' to forget everything.")
    if messages:
        print(f"(Loaded {len(messages)} earlier messages.)")

    while True:
        user_input = input("You: ").strip()
        if not user_input:
            continue
        if user_input.lower() == "quit":
            print("Bot: Bye!")
            break
        if user_input.lower() == "/reset":
            messages = []
            if os.path.exists(HISTORY_FILE):
                os.remove(HISTORY_FILE)
            chat = make_chat(messages)
            print("Bot: Memory cleared.")
            continue
        print("Bot:", get_reply(chat, messages, user_input))


if __name__ == "__main__":
    main()