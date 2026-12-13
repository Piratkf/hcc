import asyncio
import io
import json
import os
import sys
import unittest
import urllib.error
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

sys.modules.setdefault("highrise", SimpleNamespace(BaseBot=object))

from highrise_bot import HCCBot, OpenAIError, ask_openai, split_chat_message


class FakeHighrise:
    def __init__(self):
        self.messages = []

    async def chat(self, message):
        self.messages.append(message)


class HighriseBotTests(unittest.TestCase):
    def setUp(self):
        self.bot = HCCBot()
        self.bot.highrise = FakeHighrise()

    def test_bot_command_answers_question_in_russian(self):
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}),
            patch("highrise_bot.asyncio.to_thread", new=AsyncMock(return_value="Ответ по игре.")) as ask,
        ):
            asyncio.run(self.bot.on_chat(None, "/бот Как получить питомца?"))

        ask.assert_awaited_once()
        self.assertEqual(ask.await_args.args[1], "Как получить питомца?")
        self.assertEqual(self.bot.highrise.messages, ["Ответ по игре."])

    def test_bot_command_without_question_shows_usage(self):
        asyncio.run(self.bot.on_chat(None, "/бот"))

        self.assertEqual(
            self.bot.highrise.messages,
            ["Напишите вопрос после команды: /бот ваш вопрос"],
        )

    def test_bot_command_without_api_key_explains_unavailable(self):
        with patch.dict(os.environ, {}, clear=True):
            asyncio.run(self.bot.on_chat(None, "/бот Где найти питомца?"))

        self.assertEqual(self.bot.highrise.messages, ["Ответы на вопросы сейчас не настроены."])

    def test_openai_failure_is_reported_in_chat(self):
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}),
            patch(
                "highrise_bot.asyncio.to_thread",
                new=AsyncMock(side_effect=OpenAIError("request failed")),
            ),
        ):
            asyncio.run(self.bot.on_chat(None, "/бот Что нового?"))

        self.assertEqual(
            self.bot.highrise.messages,
            ["Не получилось получить ответ. Попробуйте позже."],
        )

    def test_openai_request_uses_question_and_russian_prompt(self):
        response = io.BytesIO(
            '{"choices":[{"message":{"content":"Ответ из API."}}]}'.encode("utf-8")
        )
        with (
            patch.dict(
                os.environ,
                {"OPENAI_API_KEY": "test-key", "OPENAI_MODEL": "gpt-4o-mini"},
            ),
            patch("highrise_bot.urllib.request.urlopen", return_value=response) as urlopen,
        ):
            answer = ask_openai("Как получить питомца?")

        request = urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(answer, "Ответ из API.")
        self.assertEqual(payload["messages"][1]["content"], "Как получить питомца?")
        self.assertIn("Отвечай по-русски", payload["messages"][0]["content"])
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")

    def test_unrelated_command_is_ignored(self):
        asyncio.run(self.bot.on_chat(None, "/ботов вопрос"))

        self.assertEqual(self.bot.highrise.messages, [])

    def test_openai_falls_back_to_compatible_model(self):
        fallback_response = io.BytesIO(
            '{"choices":[{"message":{"content":"Резервный ответ."}}]}'.encode("utf-8")
        )
        unavailable = urllib.error.HTTPError(
            "https://api.openai.com/v1/chat/completions",
            404,
            "model not found",
            {},
            None,
        )
        with (
            patch.dict(
                os.environ,
                {"OPENAI_API_KEY": "test-key", "OPENAI_MODEL": "missing-model"},
            ),
            patch(
                "highrise_bot.urllib.request.urlopen",
                side_effect=[unavailable, fallback_response],
            ) as urlopen,
        ):
            answer = ask_openai("Что такое Highrise?")

        self.assertEqual(answer, "Резервный ответ.")
        self.assertEqual(urlopen.call_count, 2)

    def test_long_answers_are_split_for_chat(self):
        chunks = split_chat_message("слово " * 100)

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 240 for chunk in chunks))


if __name__ == "__main__":
    unittest.main()
