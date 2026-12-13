import asyncio
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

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
        self.user = SimpleNamespace(id="user-1", username="Player")

    def test_help_lists_available_commands(self):
        asyncio.run(self.bot.on_chat(self.user, "!help"))

        self.assertEqual(len(self.bot.highrise.messages), 1)
        self.assertIn("!help", self.bot.highrise.messages[0])
        self.assertIn("!about", self.bot.highrise.messages[0])
        self.assertIn("/кубик", self.bot.highrise.messages[0])
        self.assertIn("/число <1-10>", self.bot.highrise.messages[0])

    def test_about_command_answers_room_information(self):
        asyncio.run(self.bot.on_chat(self.user, "/комната"))

        self.assertEqual(
            self.bot.highrise.messages,
            ["Добро пожаловать в нашу комнату Highrise!"],
        )

    def test_join_greeting_includes_bot_name_and_user(self):
        asyncio.run(self.bot.on_user_join(self.user, None))

        self.assertEqual(
            self.bot.highrise.messages,
            [
                "👋 Здравствуйте, Player! Добро пожаловать! Я Pav_jora22 — "
                "бот комнаты. Рад видеть вас!"
            ],
        )

    def test_dice_rolls_a_six_sided_number(self):
        with patch("highrise_bot.random.randint", return_value=6):
            asyncio.run(self.bot.on_chat(self.user, "/кубик"))

        self.assertEqual(self.bot.highrise.messages, ["🎲 Выпало 6."])

    def test_coin_toss_returns_a_side(self):
        with patch("highrise_bot.random.choice", return_value="орёл"):
            asyncio.run(self.bot.on_chat(self.user, "/монетка"))

        self.assertEqual(self.bot.highrise.messages, ["🪙 Выпало: орёл."])

    def test_correct_number_guess_awards_a_point(self):
        with patch("highrise_bot.random.randint", return_value=7):
            asyncio.run(self.bot.on_chat(self.user, "/число 7"))

        self.assertEqual(self.bot.scores["user-1"], 1)
        self.assertIn("Угадали!", self.bot.highrise.messages[0])

    def test_incorrect_number_guess_does_not_award_a_point(self):
        with patch("highrise_bot.random.randint", return_value=7):
            asyncio.run(self.bot.on_chat(self.user, "/число 6"))

        self.assertNotIn("user-1", self.bot.scores)
        self.assertEqual(
            self.bot.highrise.messages,
            ["Не угадали: выпало 7. Попробуйте ещё раз."],
        )

    def test_number_guess_rejects_out_of_range_input(self):
        asyncio.run(self.bot.on_chat(self.user, "/число 11"))

        self.assertEqual(
            self.bot.highrise.messages,
            ["Число должно быть от 1 до 10."],
        )

    def test_score_and_leaderboard_commands(self):
        self.bot.scores = {"user-1": 3, "user-2": 1}
        self.bot.usernames = {"user-1": "Player", "user-2": "Other"}

        asyncio.run(self.bot.on_chat(self.user, "/очки"))
        asyncio.run(self.bot.on_chat(self.user, "/топ"))

        self.assertEqual(self.bot.highrise.messages[0], "Player, ваш счёт: 3.")
        self.assertEqual(
            self.bot.highrise.messages[1],
            "Топ игроков: 1. Player — 3; 2. Other — 1",
        )

    def test_greeting_and_time_commands(self):
        asyncio.run(self.bot.on_chat(self.user, "/привет"))
        asyncio.run(self.bot.on_chat(self.user, "/время"))

        self.assertEqual(self.bot.highrise.messages[0], "Привет, Player!")
        self.assertRegex(self.bot.highrise.messages[1], r"Сейчас \d{2}:\d{2} UTC\.")

    def test_unrelated_command_is_ignored(self):
        asyncio.run(self.bot.on_chat(self.user, "/ботов вопрос"))

        self.assertEqual(self.bot.highrise.messages, [])


if __name__ == "__main__":
    unittest.main()
