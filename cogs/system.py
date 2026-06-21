import time

import discord
import psutil
from discord import app_commands
from discord.ext import commands

from core.database import db
from utils.components import log_entry
from utils.duration import humanize

_process = psutil.Process()
_process.cpu_percent(interval=None)  # prime the measurement window


class System(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="ping", description="Show bot latency, database latency, resource usage and uptime")
    async def ping(self, interaction: discord.Interaction) -> None:
        db_start = time.monotonic()
        try:
            await db.fetchone("SELECT 1")
            db_latency = (time.monotonic() - db_start) * 1000
            db_text = f"{db_latency:.0f}ms"
        except Exception:
            db_text = "⛔ unreachable"

        cpu_percent = _process.cpu_percent(interval=None)
        memory_mb = _process.memory_info().rss / (1024 * 1024)
        uptime = humanize(time.monotonic() - self.bot.start_time)

        fields = [
            ("Websocket", f"{self.bot.latency * 1000:.0f}ms"),
            ("Database", db_text),
            ("CPU usage", f"{cpu_percent:.1f}%"),
            ("RAM usage", f"{memory_mb:.1f} MB"),
            ("Uptime", uptime),
            ("Developer", "[Ghulq](https://github.com/ghulqdev)"),
        ]
        await interaction.response.send_message(view=log_entry("🏓 Pong!", fields, color=0x5865F2))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(System(bot))
