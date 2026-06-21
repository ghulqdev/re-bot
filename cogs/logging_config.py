import discord
from discord import app_commands
from discord.ext import commands

from core.guild_settings import get_settings, set_log_channel
from utils.components import InfoView, success, error


async def send_log(bot: commands.Bot, guild_id: int, view: InfoView) -> None:
    """Post a log entry to the guild's configured log channel, if any."""
    settings = await get_settings(guild_id)
    channel_id = settings.get("log_channel_id")
    if not channel_id:
        return
    channel = bot.get_channel(channel_id)
    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except discord.HTTPException:
            return
    try:
        await channel.send(view=view)
    except discord.HTTPException:
        pass


class LoggingConfig(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    logging_group = app_commands.Group(name="logging", description="Configure the moderation/blacklist log channel")

    @logging_group.command(name="setchannel", description="Set the channel where blacklist hits get logged")
    @app_commands.describe(channel="Channel to send blacklist join/invite logs to")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setchannel(self, interaction: discord.Interaction, channel: discord.TextChannel) -> None:
        await set_log_channel(interaction.guild_id, channel.id)
        await interaction.response.send_message(
            view=success("Log channel set", f"Blacklist events will now be logged in {channel.mention}."),
            ephemeral=True,
        )

    @logging_group.command(name="disable", description="Stop logging blacklist events")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def disable(self, interaction: discord.Interaction) -> None:
        await set_log_channel(interaction.guild_id, None)
        await interaction.response.send_message(
            view=success("Logging disabled", "Blacklist events will no longer be logged."),
            ephemeral=True,
        )

    @setchannel.error
    @disable.error
    async def on_error(self, interaction: discord.Interaction, exc: app_commands.AppCommandError) -> None:
        if isinstance(exc, app_commands.MissingPermissions):
            await interaction.response.send_message(
                view=error("Missing permissions", "You need **Manage Server** to do this."),
                ephemeral=True,
            )
            return
        raise exc


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(LoggingConfig(bot))
