import discord
from discord.ext import commands, tasks


class Status(commands.Cog):
    """Keeps the bot's presence in sync with its server count."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.refresh_presence.start()

    def cog_unload(self) -> None:
        self.refresh_presence.cancel()

    @tasks.loop(minutes=10)
    async def refresh_presence(self) -> None:
        await self._apply_presence()

    @refresh_presence.before_loop
    async def _before(self) -> None:
        await self.bot.wait_until_ready()

    async def _apply_presence(self) -> None:
        count = len(self.bot.guilds)
        activity = discord.Activity(type=discord.ActivityType.watching, name=f"Monitoring {count} Servers")
        await self.bot.change_presence(activity=activity)

    @commands.Cog.listener()
    async def on_ready(self) -> None:
        await self._apply_presence()

    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild) -> None:
        await self._apply_presence()

    @commands.Cog.listener()
    async def on_guild_remove(self, guild: discord.Guild) -> None:
        await self._apply_presence()


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Status(bot))
