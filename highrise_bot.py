from highrise import BaseBot


class HCCBot(BaseBot):
    HELP_COMMANDS = {"!help", "/help", "!помощь", "/помощь", "!команды", "/команды"}
    ABOUT_COMMANDS = {"!about", "/about", "!комната", "/комната"}

    async def on_start(self, session_metadata):
        print("HCC bot connected", flush=True)

    async def on_chat(self, user, message):
        parts = message.strip().split(maxsplit=1)
        command = parts[0].casefold() if parts else ""

        if command in self.HELP_COMMANDS:
            await self.highrise.chat(
                "Команды: !help или !помощь — список команд; "
                "!about или !комната — информация о комнате."
            )
        elif command in self.ABOUT_COMMANDS:
            await self.highrise.chat(
                "Добро пожаловать в нашу комнату Highrise!"
            )
        elif command == "/бот":
            await self.highrise.chat(
                "ИИ-ответы отключены. Доступны команды: !help и !about."
            )
