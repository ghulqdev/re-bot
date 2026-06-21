import asyncio
import logging
import time

import discord
from discord.ext import commands

import config
from core.database import db

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("rebot")

COGS = (
    "cogs.status",
    "cogs.logging_config",
    "cogs.blacklist",
    "cogs.whitelist",
    "cogs.staff",
    "cogs.personalization",
    "cogs.tickets",
    "cogs.giveaways",
    "cogs.starboard",
    "cogs.moderation",
    "cogs.automod",
    "cogs.applications",
    "cogs.system",
)


class REBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(command_prefix=commands.when_mentioned, intents=intents)
        self.db = db
        self.start_time = time.monotonic()

    async def setup_hook(self) -> None:
        await self.db.connect()
        for cog in COGS:
            await self.load_extension(cog)
            log.info("Loaded %s", cog)
        await self.tree.sync()

    async def close(self) -> None:
        await self.db.close()
        await super().close()


async def main() -> None:
    bot = REBot()
    async with bot:
        await bot.start(config.DISCORD_TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
