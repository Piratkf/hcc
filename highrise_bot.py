import asyncio
import json
import logging
import os
import random
import re
import time
import urllib.error
import urllib.request

from highrise import BaseBot, ResponseError


LOGGER = logging.getLogger(__name__)
BOT_NAME = os.getenv("BOT_NAME", "Pav_jora22")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
ANNOUNCEMENT_INTERVAL = 120
AI_COOLDOWN = 15
MAX_AI_QUESTION_LENGTH = 1000
MAX_AI_ANSWER_LENGTH = 240


def _request_ai_answer(api_key, question):
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent",
        data=json.dumps(
            {
                "systemInstruction": {
                    "parts": [
                        {
                            "text": (
                                "Ты дружелюбный помощник комнаты Highrise. "
                                "Отвечай по-русски кратко, понятно и доброжелательно."
                            )
                        }
                    ]
                },
                "contents": [{"parts": [{"text": question}]}],
                "generationConfig": {"maxOutputTokens": 220},
            }
        ).encode("utf-8"),
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Gemini API returned HTTP {error.code}") from error
    except OSError as error:
        raise RuntimeError("Could not reach Gemini API") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Gemini API returned invalid JSON") from error

    try:
        parts = result["candidates"][0]["content"]["parts"]
        answer = "".join(part.get("text", "") for part in parts).strip()
    except (IndexError, KeyError, TypeError, AttributeError) as error:
        raise RuntimeError("Gemini API response did not contain an answer") from error

    if not answer:
        raise RuntimeError("Gemini API returned an empty answer")
    if len(answer) > MAX_AI_ANSWER_LENGTH:
        answer = answer[: MAX_AI_ANSWER_LENGTH - 3].rsplit(" ", 1)[0] + "..."
    return answer


class HCCBot(BaseBot):
    HELP_COMMANDS = {
        "!help",
        "/help",
        "!помощь",
        "/помощь",
        "!команды",
        "/команды",
    }
    ABOUT_COMMANDS = {"!about", "/about", "!комната", "/комната"}
    RIDDLES = (
        ("Чем больше из неё берёшь, тем больше она становится. Что это?", "яма"),
        ("Что можно увидеть с закрытыми глазами?", "сон"),
        ("Без окон, без дверей — полна горница людей. Что это?", "огурец"),
    )
    ANNOUNCEMENT = (
        "Игры: !кубик, !монетка, !загадка → !ответ <слово>, !кнб. "
        "Реакции: !поклон, !сердце, !волна, !подмигни. "
        f"ИИ: упомяни {BOT_NAME} (нужен ключ). "
        "Нравится комната? Угости бота Голдой — мне будет приятно! 💛"
    )

    def __init__(self):
        self._active_riddle = None
        self._ai_last_request = {}
        self._announcement_scheduled = False

    async def on_start(self, session_metadata):
        print("HCC bot connected")
        if not self._announcement_scheduled:
            self._announcement_scheduled = True
            self.highrise.call_in(
                self._send_announcement,
                ANNOUNCEMENT_INTERVAL,
            )

    async def on_user_join(self, user, position):
        try:
            await self.highrise.chat(
                f"Привет, {user.username}! Добро пожаловать в комнату! 👋 "
                "Загляни в !help — там игры и команды."
            )
        except ResponseError as error:
            LOGGER.warning("Could not greet joining user %s: %s", user.id, error)
        try:
            await self.highrise.send_emote("emote-bow", user.id)
        except ResponseError as error:
            LOGGER.warning("Could not bow to joining user %s: %s", user.id, error)

    async def on_chat(self, user, message):
        command = message.strip().casefold()

        if command in self.HELP_COMMANDS:
            await self.highrise.chat(
                "Команды: !help/!помощь, !кубик, !монетка, !загадка, "
                "!ответ <слово>, !кнб <камень|ножницы|бумага>, !поклон, "
                "!сердце, !волна, !подмигни, !about. "
                f"ИИ: упомяни {BOT_NAME} (нужен GEMINI_API_KEY)."
            )
        elif command in self.ABOUT_COMMANDS:
            await self.highrise.chat(
                "Добро пожаловать в нашу комнату Highrise! Здесь можно "
                "поиграть, пообщаться и повеселиться."
            )
        elif command == "!кубик":
            await self.highrise.chat(
                f"🎲 Выпало {random.randint(1, 6)}! Твоя удача сегодня на высоте."
            )
        elif command == "!монетка":
            result = random.choice(("орёл", "решка"))
            await self.highrise.chat(f"🪙 Выпала {result}!")
        elif command == "!загадка":
            self._active_riddle = random.choice(self.RIDDLES)
            await self.highrise.chat(f"🧩 Загадка: {self._active_riddle[0]}")
        elif command == "!ответ" or command.startswith("!ответ "):
            await self._check_riddle_answer(message)
        elif command == "!кнб" or command.startswith("!кнб "):
            await self._play_rock_paper_scissors(message)
        elif command == "!поклон":
            await self._send_bow(user.id)
        elif command in {"!сердце", "!волна", "!подмигни"}:
            reaction = {
                "!сердце": "heart",
                "!волна": "wave",
                "!подмигни": "wink",
            }[command]
            await self._send_reaction(user.id, reaction)
        else:
            await self._answer_when_addressed(user, message)

    async def _send_announcement(self):
        self.highrise.call_in(self._send_announcement, ANNOUNCEMENT_INTERVAL)
        try:
            await self.highrise.chat(self.ANNOUNCEMENT)
        except ResponseError as error:
            LOGGER.warning("Could not send periodic announcement: %s", error)

    async def _send_bow(self, user_id):
        try:
            await self.highrise.send_emote("emote-bow", user_id)
        except ResponseError as error:
            LOGGER.warning("Could not send bow to user %s: %s", user_id, error)
            await self.highrise.chat("Поклон не сработал — попробуй ещё раз! 🙇")

    async def _send_reaction(self, user_id, reaction):
        try:
            await self.highrise.react(reaction, user_id)
        except ResponseError as error:
            LOGGER.warning(
                "Could not send %s reaction to %s: %s", reaction, user_id, error
            )
            await self.highrise.chat("Реакция не сработала — попробуй ещё раз!")

    async def _check_riddle_answer(self, message):
        answer = message.strip()[len("!ответ") :].strip()
        if not answer:
            await self.highrise.chat("Напиши ответ так: !ответ <слово>")
        elif self._active_riddle is None:
            await self.highrise.chat("Сначала попроси загадку командой !загадка.")
        elif _normalize(answer) == _normalize(self._active_riddle[1]):
            self._active_riddle = None
            await self.highrise.chat("🎉 Верно! Отлично разгадано!")
        else:
            await self.highrise.chat("Пока не угадал — попробуй ещё раз! 😉")

    async def _play_rock_paper_scissors(self, message):
        choices = {"камень", "ножницы", "бумага"}
        parts = message.casefold().split(maxsplit=1)
        if len(parts) != 2 or parts[1] not in choices:
            await self.highrise.chat(
                "Выбери вариант: !кнб камень, !кнб ножницы или !кнб бумага."
            )
            return

        player = parts[1]
        bot_choice = random.choice(tuple(choices))
        if player == bot_choice:
            outcome = "Ничья!"
        elif (player, bot_choice) in {
            ("камень", "ножницы"),
            ("ножницы", "бумага"),
            ("бумага", "камень"),
        }:
            outcome = "Ты победил!"
        else:
            outcome = "В этот раз я победил!"
        await self.highrise.chat(f"✊ Я выбрал: {bot_choice}. {outcome}")

    async def _answer_when_addressed(self, user, message):
        name_pattern = re.compile(
            rf"(?<!\w)@?{re.escape(BOT_NAME)}(?!\w)",
            re.IGNORECASE,
        )
        if not name_pattern.search(message):
            return

        question = name_pattern.sub("", message).strip(" \t,.:;!?—-")
        if not question:
            await self.highrise.chat("Я здесь! Напиши вопрос после имени бота 😊")
            return

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            await self.highrise.chat(
                "ИИ пока не подключён. Владельцу комнаты нужно добавить "
                "GEMINI_API_KEY в переменные Railway."
            )
            return

        now = time.monotonic()
        self._ai_last_request = {
            user_id: timestamp
            for user_id, timestamp in self._ai_last_request.items()
            if now - timestamp < AI_COOLDOWN
        }
        last_request = self._ai_last_request.get(user.id)
        if last_request is not None and now - last_request < AI_COOLDOWN:
            await self.highrise.chat("Секундочку, я ещё обдумываю прошлый вопрос 🙂")
            return
        self._ai_last_request[user.id] = now

        try:
            answer = await asyncio.to_thread(
                _request_ai_answer,
                api_key,
                question[:MAX_AI_QUESTION_LENGTH],
            )
        except RuntimeError as error:
            LOGGER.warning("AI answer failed for user %s: %s", user.id, error)
            await self.highrise.chat(
                "Сейчас не получилось связаться с ИИ. Попробуй немного позже."
            )
            return
        await self.highrise.chat(answer)


def _normalize(answer):
    return re.sub(r"[^\w]", "", answer.casefold().replace("ё", "е"))
