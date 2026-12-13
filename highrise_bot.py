import asyncio
import json
import os
import time
import urllib.error
import urllib.request

from highrise import BaseBot


OPENAI_CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"
DEFAULT_OPENAI_MODEL = "gpt-5.4-mini"
MAX_CHAT_MESSAGE_LENGTH = 240


class OpenAIError(Exception):
    pass


def ask_openai(question):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise OpenAIError("OPENAI_API_KEY is not configured")
    configured_model = os.environ.get("OPENAI_MODEL")
    models = [configured_model or DEFAULT_OPENAI_MODEL]
    if "gpt-4o-mini" not in models:
        models.append("gpt-4o-mini")

    last_error = None
    for model_index, model in enumerate(models):
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Ты — помощник по мобильной игре Highrise. Отвечай по-русски, "
                        "дружелюбно и кратко, не более чем в нескольких предложениях. "
                        "Не выдумывай факты: если не уверен или информация могла "
                        "измениться, прямо скажи об этом."
                    ),
                },
                {"role": "user", "content": question},
            ],
            "max_completion_tokens": 700,
            **({"reasoning_effort": "low"} if model.startswith(("gpt-5", "o")) else {}),
        }
        request = urllib.request.Request(
            OPENAI_CHAT_COMPLETIONS_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        for attempt in range(2):
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    data = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as error:
                last_error = OpenAIError(f"OpenAI API returned HTTP {error.code}")
                if error.code in (429, 500, 502, 503, 504):
                    if attempt == 0:
                        time.sleep(2)
                        continue
                break
            except (
                urllib.error.URLError,
                TimeoutError,
                UnicodeDecodeError,
                json.JSONDecodeError,
            ) as error:
                last_error = OpenAIError("OpenAI API request failed")
                if attempt == 0:
                    time.sleep(2)
                    continue
                break

            choices = data.get("choices") if isinstance(data, dict) else None
            first_choice = choices[0] if isinstance(choices, list) and choices else None
            message = first_choice.get("message") if isinstance(first_choice, dict) else None
            answer = message.get("content") if isinstance(message, dict) else None
            if isinstance(answer, str) and answer.strip():
                return answer.strip()
            last_error = OpenAIError("OpenAI API returned an empty answer")
            break

    raise last_error or OpenAIError("OpenAI API request failed")


def split_chat_message(message):
    chunks = []
    remaining = message.strip()
    while len(remaining) > MAX_CHAT_MESSAGE_LENGTH:
        split_at = remaining.rfind(" ", 0, MAX_CHAT_MESSAGE_LENGTH + 1)
        if split_at <= 0:
            split_at = MAX_CHAT_MESSAGE_LENGTH
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    if remaining:
        chunks.append(remaining)
    return chunks


class HCCBot(BaseBot):
    HELP_COMMANDS = {"!help", "/help", "!помощь", "/помощь", "!команды", "/команды"}
    ABOUT_COMMANDS = {"!about", "/about", "!комната", "/комната"}

    async def on_start(self, session_metadata):
        print("HCC bot connected")

    async def on_chat(self, user, message):
        parts = message.strip().split(maxsplit=1)
        command = parts[0].casefold() if parts else ""

        if command in self.HELP_COMMANDS:
            await self.highrise.chat(
                "Команды: !help или !помощь — список команд; "
                "!about или !комната — информация о комнате; "
                "/бот вопрос — задать вопрос об игре Highrise."
            )
        elif command in self.ABOUT_COMMANDS:
            await self.highrise.chat(
                "Добро пожаловать в нашу комнату Highrise!"
            )
        elif command == "/бот":
            if len(parts) == 1:
                await self.highrise.chat("Напишите вопрос после команды: /бот ваш вопрос")
                return
            if not os.environ.get("OPENAI_API_KEY"):
                await self.highrise.chat("Ответы на вопросы сейчас не настроены.")
                return

            try:
                answer = await asyncio.to_thread(ask_openai, parts[1])
            except OpenAIError as error:
                print(f"Highrise bot question failed: {error}")
                await self.highrise.chat("Не получилось получить ответ. Попробуйте позже.")
                return

            for index, chunk in enumerate(split_chat_message(answer)):
                if index:
                    await asyncio.sleep(1)
                await self.highrise.chat(chunk)
