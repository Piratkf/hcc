from highrise import BaseBot


class HCCBot(BaseBot):
    HELP_COMMANDS = {"!help", "/help", "!помощь", "/помощь", "!команды", "/команды"}
    ABOUT_COMMANDS = {"!about", "/about", "!комната", "/комната"}

    async def on_start(self, session_metadata):
        print("HCC bot connected")

    async def on_chat(self, user, message):
        command = message.strip().casefold()

        if command in self.HELP_COMMANDS:
            await self.highrise.chat(
                "Команды: !help или !помощь — список команд; "
                "!about или !комната — информация о комнате."
            )
        elif command in self.ABOUT_COMMANDS:
            await self.highrise.chat(
                "Добро пожаловать в нашу комнату Highrise!"
            )
