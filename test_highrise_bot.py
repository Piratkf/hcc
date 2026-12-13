import asyncio
import sys
import unittest
from types import SimpleNamespace

sys.modules.setdefault("highrise", SimpleNamespace(BaseBot=object))

from highrise_bot import HCCBot


class FakeHighrise:
    def __init__(self):
        self.messages = []

    async def chat(self, message):
        self.messages.append(message)


class HighriseBotTests(unittest.TestCase):
    def setUp(self):
        self.bot = HCCBot()
        self.bot.highrise = FakeHighrise()

    def test_help_lists_available_commands_without_ai(self):
        asyncio.run(self.bot.on_chat(None, "!help"))

        self.assertEqual(len(self.bot.highrise.messages), 1)
        self.assertIn("!help", self.bot.highrise.messages[0])
        self.assertIn("!about", self.bot.highrise.messages[0])
        self.assertNotIn("/бот", self.bot.highrise.messages[0])

    def test_about_command_answers_room_information(self):
        asyncio.run(self.bot.on_chat(None, "/комната"))

        self.assertEqual(
            self.bot.highrise.messages,
            ["Добро пожаловать в нашу комнату Highrise!"],
        )

    def test_bot_command_explains_ai_is_disabled(self):
        asyncio.run(self.bot.on_chat(None, "/бот Где найти питомца?"))

        self.assertEqual(
            self.bot.highrise.messages,
            ["ИИ-ответы отключены. Доступны команды: !help и !about."],
        )

    def test_unrelated_command_is_ignored(self):
        asyncio.run(self.bot.on_chat(None, "/ботов вопрос"))

        self.assertEqual(self.bot.highrise.messages, [])


if __name__ == "__main__":
    unittest.main()
