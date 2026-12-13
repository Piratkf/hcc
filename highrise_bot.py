import asyncio
import random
from datetime import datetime, timezone

from highrise import BaseBot, ResponseError


GAME_REMINDER_INTERVAL_SECONDS = 120
GAME_REMINDER_MESSAGE = "🎲 Сыграем? Напишите /кубик, выберите число от 1 до 10!"
GOLD_PROMOTION_REMINDER_INTERVAL_SECONDS = 300
GOLD_PROMOTION_REMINDER_MESSAGE = "Скиньте мне на продвижение Голды ❤️🔥"


class HCCBot(BaseBot):
    HELP_COMMANDS = {"!help", "/help", "!помощь", "/помощь", "!команды", "/команды"}
    ABOUT_COMMANDS = {"!about", "/about", "!комната", "/комната"}
    DICE_COMMANDS = {"/кубик", "!кубик", "/dice"}
    COIN_COMMANDS = {"/монетка", "!монетка", "/coin"}
    GUESS_COMMANDS = {"/число", "!число"}
    GREETING_COMMANDS = {"/привет", "!привет", "/hello"}
    TIME_COMMANDS = {"/время", "!время"}
    SCORE_COMMANDS = {"/очки", "!очки"}
    LEADERBOARD_COMMANDS = {"/топ", "!топ"}

    def __init__(self):
        super().__init__()
        self.scores = {}
        self.usernames = {}
        self.dice_games = set()
        self.dice_game_lock = asyncio.Lock()
        self.connection_ready = asyncio.Event()
        self.reminder_tasks = {}

    async def before_start(self, tg):
        self.connection_ready.clear()
        reminders = (
            ("game", GAME_REMINDER_INTERVAL_SECONDS, GAME_REMINDER_MESSAGE),
            (
                "gold promotion",
                GOLD_PROMOTION_REMINDER_INTERVAL_SECONDS,
                GOLD_PROMOTION_REMINDER_MESSAGE,
            ),
        )
        for name, interval, message in reminders:
            task = self.reminder_tasks.get(name)
            if task is None or task.done():
                self.reminder_tasks[name] = tg.create_task(
                    self._announce_periodically(name, interval, message)
                )

    async def on_start(self, session_metadata):
        print("HCC bot connected", flush=True)
        self.connection_ready.set()

    async def _announce_periodically(self, name, interval, message):
        while True:
            await self.connection_ready.wait()
            await asyncio.sleep(interval)
            if not self.connection_ready.is_set():
                continue

            try:
                await self.highrise.chat(message)
            except (OSError, ResponseError) as error:
                print(f"Highrise {name} reminder failed: {error}", flush=True)

    async def on_user_join(self, user, position):
        await self.highrise.chat(
            f"👋 Здравствуйте, {user.username}! Добро пожаловать! "
            "Я Pav_jora22 — бот комнаты. Рад видеть вас!"
        )

    async def on_chat(self, user, message):
        self.usernames[user.id] = user.username
        parts = message.strip().split(maxsplit=1)
        command = parts[0].casefold() if parts else ""

        if command in self.HELP_COMMANDS:
            await self.highrise.chat(
                "Команды: !help/!помощь; !about/!комната; "
                "/кубик (угадай 1-10); /монетка; "
                "/число <1-10>; /привет; /время; "
                "/очки; /топ."
            )
        elif command in self.ABOUT_COMMANDS:
            await self.highrise.chat("Добро пожаловать в нашу комнату Highrise!")
        elif command in self.DICE_COMMANDS:
            self.dice_games.add(user.id)
            await self.highrise.chat(
                f"{user.username}, выбери число от 1 до 10 и отправь его сообщением."
            )
        elif command in self.COIN_COMMANDS:
            await self.highrise.chat(f"🪙 Выпало: {random.choice(('орёл', 'решка'))}.")
        elif command in self.GUESS_COMMANDS:
            await self._guess_number(user, parts)
        elif command in self.GREETING_COMMANDS:
            await self.highrise.chat(f"Привет, {user.username}!")
        elif command in self.TIME_COMMANDS:
            current_time = datetime.now(timezone.utc).strftime("%H:%M")
            await self.highrise.chat(f"Сейчас {current_time} UTC.")
        elif command in self.SCORE_COMMANDS:
            score = self.scores.get(user.id, 0)
            await self.highrise.chat(f"{user.username}, ваш счёт: {score}.")
        elif command in self.LEADERBOARD_COMMANDS:
            await self._show_leaderboard()
        elif user.id in self.dice_games:
            try:
                guess = int(message.strip())
            except ValueError:
                return

            if not 1 <= guess <= 10:
                await self.highrise.chat("Выберите целое число от 1 до 10.")
                return

            self.dice_games.remove(user.id)
            async with self.dice_game_lock:
                for count in (1, 2, 3):
                    await self.highrise.chat(str(count))
                    await asyncio.sleep(1)

                answer = random.randint(1, 10)
                if guess == answer:
                    self.scores[user.id] = self.scores.get(user.id, 0) + 1
                    await self.highrise.chat(
                        f"🎲 Выпало {answer}. {user.username}, угадали! "
                        f"+1 очко; всего {self.scores[user.id]}."
                    )
                else:
                    await self.highrise.chat(
                        f"🎲 Выпало {answer}. {user.username}, не угадали. "
                        "Попробуйте ещё раз: /кубик."
                    )

    async def _guess_number(self, user, parts):
        if len(parts) != 2:
            await self.highrise.chat("Использование: /число <1-10>.")
            return

        try:
            guess = int(parts[1])
        except ValueError:
            await self.highrise.chat("Введите целое число от 1 до 10.")
            return

        if not 1 <= guess <= 10:
            await self.highrise.chat("Число должно быть от 1 до 10.")
            return

        answer = random.randint(1, 10)
        if guess == answer:
            self.scores[user.id] = self.scores.get(user.id, 0) + 1
            await self.highrise.chat(
                f"Угадали! Выпало {answer}. +1 очко; всего {self.scores[user.id]}."
            )
        else:
            await self.highrise.chat(f"Не угадали: выпало {answer}. Попробуйте ещё раз.")

    async def _show_leaderboard(self):
        leaders = sorted(
            self.scores.items(),
            key=lambda entry: (-entry[1], self.usernames.get(entry[0], "")),
        )[:5]
        if not leaders:
            await self.highrise.chat("Таблица очков пока пустая.")
            return

        entries = [
            f"{rank}. {self.usernames.get(user_id, user_id)[:15]} — {score}"
            for rank, (user_id, score) in enumerate(leaders, start=1)
        ]
        await self.highrise.chat("Топ игроков: " + "; ".join(entries))
