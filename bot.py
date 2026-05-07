import telebot
import anthropic
import requests
import base64
import os

bot = telebot.TeleBot(os.environ['TELEGRAM_TOKEN'])
claude = anthropic.Anthropic(api_key=os.environ['ANTHROPIC_API_KEY'])

history = {}  # chatId → список сообщений

@bot.message_handler(func=lambda m: True)
def handle(msg):
    chat_id = msg.chat.id
    text = msg.text or ''

    # Накапливаем историю
    history.setdefault(chat_id, [])
    history[chat_id].append({"role": "user", "content": text})

    # /summary
    if text == '/summary':
        r = claude.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1000,
            system="Делай краткое summary рабочего чата на русском.",
            messages=history[chat_id][-50:]
        )
        bot.reply_to(msg, r.content[0].text)

    # /jira текст задачи
    elif text.startswith('/jira '):
        desc = text[6:]
        r = claude.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=300,
            messages=[{"role": "user", "content": f'Сформулируй Jira задачу из: "{desc}". Ответь только JSON: {{"summary":"...","description":"..."}}'}]
        )
        import json
        task = json.loads(r.content[0].text)

        creds = base64.b64encode(f"{os.environ['JIRA_EMAIL']}:{os.environ['JIRA_TOKEN']}".encode()).decode()
        res = requests.post(
            f"{os.environ['JIRA_URL']}/rest/api/3/issue",
            headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json"},
            json={"fields": {
                "project": {"key": os.environ['JIRA_PROJECT']},
                "summary": task["summary"],
                "description": {"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [{"type": "text", "text": task["description"]}]}]},
                "issuetype": {"name": "Task"}
            }}
        )
        key = res.json().get("key", "?")
        bot.reply_to(msg, f"✅ Задача создана: {os.environ['JIRA_URL']}/browse/{key}")

bot.infinity_polling()