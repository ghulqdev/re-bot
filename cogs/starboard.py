import discord
from discord import app_commands
from discord.ext import commands

import core.starboard as sb
from utils.components import error, success

STARBOARD_COLOR = 0xFFD700


def _build_starboard_view(message: discord.Message, emoji: str, star_count: int) -> discord.ui.LayoutView:
    view = discord.ui.LayoutView(timeout=None)
    container_children = [
        discord.ui.TextDisplay(f"### {emoji} {star_count} | {message.channel.mention}"),
    ]
    if message.content:
        container_children.append(discord.ui.TextDisplay(message.content[:3900]))
    if message.attachments:
        urls = "\n".join(a.url for a in message.attachments if a.content_type and a.content_type.startswith("image/"))
        if urls:
            container_children.append(discord.ui.MediaGallery(*[discord.MediaGalleryItem(a.url) for a in message.attachments if a.content_type and a.content_type.startswith("image/")][:10]))
    container_children.append(discord.ui.Separator(spacing=discord.SeparatorSpacing.small))
    container_children.append(discord.ui.TextDisplay(f"-# By {message.author.mention} • [Jump to message]({message.jump_url})"))
    container = discord.ui.Container(*container_children, accent_color=STARBOARD_COLOR)
    view.add_item(container)
    return view


class Starboard(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    starboard_group = app_commands.Group(name="starboard", description="Configure the starboard")

    @starboard_group.command(name="setup", description="Configure the starboard channel, emoji and star threshold")
    @app_commands.describe(channel="Channel starred messages get posted to", emoji="Emoji used to star messages (any emoji or custom emoji)", threshold="How many stars are needed to get posted")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setup(self, interaction: discord.Interaction, channel: discord.TextChannel, emoji: str, threshold: int = 3) -> None:
        try:
            parsed = discord.PartialEmoji.from_str(emoji)
        except Exception:
            await interaction.response.send_message(view=error("Invalid emoji", "Couldn't parse that emoji."), ephemeral=True)
            return
        if threshold < 1:
            await interaction.response.send_message(view=error("Invalid threshold", "Threshold must be at least 1."), ephemeral=True)
            return
        await sb.configure(interaction.guild_id, channel.id, str(parsed), threshold)
        await interaction.response.send_message(
            view=success("Starboard configured", f"Messages with {emoji} x{threshold} will be posted to {channel.mention}."), ephemeral=True
        )

    @starboard_group.command(name="disable", description="Disable the starboard")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def disable(self, interaction: discord.Interaction) -> None:
        disabled = await sb.set_enabled(interaction.guild_id, False)
        view = success("Starboard disabled", "No new messages will be posted.") if disabled else error("Not configured", "Starboard hasn't been set up yet.")
        await interaction.response.send_message(view=view, ephemeral=True)

    async def cog_app_command_error(self, interaction: discord.Interaction, exc: app_commands.AppCommandError) -> None:
        if isinstance(exc, app_commands.MissingPermissions):
            await interaction.response.send_message(view=error("Missing permissions", "You need **Manage Server** to do this."), ephemeral=True)
            return
        raise exc

    async def _handle_reaction(self, payload: discord.RawReactionActionEvent) -> None:
        if payload.guild_id is None:
            return
        settings = await sb.get_settings(payload.guild_id)
        if settings is None or not settings["enabled"]:
            return
        if str(payload.emoji) != settings["emoji"]:
            return
        if payload.channel_id == settings["channel_id"]:
            return

        channel = self.bot.get_channel(payload.channel_id)
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(payload.channel_id)
            except discord.HTTPException:
                return
        try:
            message = await channel.fetch_message(payload.message_id)
        except discord.HTTPException:
            return

        star_count = 0
        for reaction in message.reactions:
            if str(reaction.emoji) == settings["emoji"]:
                star_count = reaction.count
                break

        starboard_channel = self.bot.get_channel(settings["channel_id"])
        if starboard_channel is None:
            try:
                starboard_channel = await self.bot.fetch_channel(settings["channel_id"])
            except discord.HTTPException:
                return

        existing = await sb.get_post(message.id)

        if star_count < settings["threshold"]:
            if existing is not None:
                if star_count <= 0:
                    try:
                        starboard_message = await starboard_channel.fetch_message(existing["starboard_message_id"])
                        await starboard_message.delete()
                    except discord.HTTPException:
                        pass
                    await sb.delete_post(message.id)
                else:
                    await sb.update_star_count(message.id, star_count)
            return

        view = _build_starboard_view(message, settings["emoji"], star_count)
        if existing is not None:
            try:
                starboard_message = await starboard_channel.fetch_message(existing["starboard_message_id"])
                await starboard_message.edit(view=view)
                await sb.update_star_count(message.id, star_count)
            except discord.HTTPException:
                pass
            return

        try:
            starboard_message = await starboard_channel.send(view=view)
        except discord.HTTPException:
            return
        await sb.create_post(payload.guild_id, message.id, message.channel.id, starboard_message.id, star_count)

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent) -> None:
        await self._handle_reaction(payload)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent) -> None:
        await self._handle_reaction(payload)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Starboard(bot))
