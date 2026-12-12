from highrise import BaseBot


class HCCBot(BaseBot):
    async def on_start(self, session_metadata):
        print("HCC bot connected")

    async def on_chat(self, user, message):
        command = message.strip().lower()

        if command == "!help":
            await self.highrise.chat(
                "Commands: !help - help, !about - about this room"
            )
        elif command == "!about":
            await self.highrise.chat(
                "Welcome to our Highrise room."
            )
