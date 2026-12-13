import json
import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


highrise_stub = types.ModuleType("highrise")
highrise_stub.BaseBot = type("BaseBot", (), {})
highrise_stub.ResponseError = type("ResponseError", (Exception,), {})
sys.modules["highrise"] = highrise_stub

import highrise_bot


class FakeHighrise:
    def __init__(self):
        self.messages = []
        self.emotes = []
        self.reactions = []
        self.scheduled = []

    async def chat(self, message):
        self.messages.append(message)

    async def send_emote(self, emote_id, user_id=None):
        self.emotes.append((emote_id, user_id))

    async def react(self, reaction, user_id):
        self.reactions.append((reaction, user_id))

    def call_in(self, callback, delay):
        self.scheduled.append((callback, delay))


class HighriseBotTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bot = highrise_bot.HCCBot()
        self.bot.highrise = FakeHighrise()
        self.user = types.SimpleNamespace(id="user-1", username="Alice")

    async def test_join_welcomes_user_and_bows(self):
        await self.bot.on_user_join(self.user, None)

        self.assertIn("Alice", self.bot.highrise.messages[0])
        self.assertEqual(self.bot.highrise.emotes, [("emote-bow", "user-1")])

    async def test_announcement_is_scheduled_once_and_repeats(self):
        await self.bot.on_start(None)
        await self.bot.on_start(None)

        self.assertEqual(len(self.bot.highrise.scheduled), 1)
        callback, delay = self.bot.highrise.scheduled[0]
        self.assertEqual(delay, 120)

        await callback()
        self.assertIn("Голдой", self.bot.highrise.messages[-1])
        self.assertEqual(self.bot.highrise.scheduled[-1][1], 120)

    async def test_games_and_reactions(self):
        with patch.object(highrise_bot.random, "randint", return_value=4):
            await self.bot.on_chat(self.user, "!кубик")
        self.assertIn("4", self.bot.highrise.messages[-1])

        with patch.object(highrise_bot.random, "choice", return_value="орёл"):
            await self.bot.on_chat(self.user, "!монетка")
        self.assertIn("орёл", self.bot.highrise.messages[-1])

        with patch.object(
            highrise_bot.random, "choice", return_value=self.bot.RIDDLES[0]
        ):
            await self.bot.on_chat(self.user, "!загадка")
        await self.bot.on_chat(self.user, "!ответ ЯМА!")
        self.assertIn("Верно", self.bot.highrise.messages[-1])

        with patch.object(highrise_bot.random, "choice", return_value="камень"):
            await self.bot.on_chat(self.user, "!кнб ножницы")
        self.assertIn("победил", self.bot.highrise.messages[-1])

        await self.bot.on_chat(self.user, "!волна")
        self.assertEqual(self.bot.highrise.reactions, [("wave", "user-1")])

    async def test_help_is_russian_and_unknown_messages_are_ignored(self):
        await self.bot.on_chat(self.user, "!help")
        self.assertIn("Команды:", self.bot.highrise.messages[-1])
        self.assertIn("!кубик", self.bot.highrise.messages[-1])

        count = len(self.bot.highrise.messages)
        await self.bot.on_chat(self.user, "обычное сообщение")
        await self.bot.on_chat(self.user, "!ответошибка")
        await self.bot.on_chat(self.user, "!кнбкамень")
        self.assertEqual(len(self.bot.highrise.messages), count)

    async def test_ai_answers_only_when_bot_is_addressed(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            with patch.object(highrise_bot, "_request_ai_answer", return_value="Привет!"):
                await self.bot.on_chat(
                    self.user, "Pav_jora22, расскажи что-нибудь"
                )
        self.assertEqual(self.bot.highrise.messages[-1], "Привет!")

        count = len(self.bot.highrise.messages)
        await self.bot.on_chat(self.user, "Как дела?")
        self.assertEqual(len(self.bot.highrise.messages), count)

    async def test_ai_without_key_explains_railway_setup(self):
        with patch.dict(os.environ, {}, clear=True):
            await self.bot.on_chat(self.user, "@Pav_jora22, какой сегодня день?")

        self.assertIn("GEMINI_API_KEY", self.bot.highrise.messages[-1])

    def test_ai_request_uses_gemini_and_extracts_answer(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = json.dumps(
            {
                "candidates": [
                    {"content": {"parts": [{"text": "Привет из ИИ!"}]}}
                ]
            }
        ).encode("utf-8")

        with patch.object(
            highrise_bot.urllib.request, "urlopen", return_value=response
        ) as urlopen:
            answer = highrise_bot._request_ai_answer("test-key", "Привет?")

        request = urlopen.call_args.args[0]
        self.assertEqual(answer, "Привет из ИИ!")
        self.assertEqual(request.get_header("X-goog-api-key"), "test-key")
        payload = json.loads(request.data)
        self.assertEqual(payload["contents"][0]["parts"][0]["text"], "Привет?")


if __name__ == "__main__":
    unittest.main()
