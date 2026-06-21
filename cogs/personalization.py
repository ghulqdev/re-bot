import base64

import discord
from discord import app_commands
from discord.ext import commands

import config
import core.bot_plus as bot_plus
from cogs.blacklist import is_re_guild
from utils.components import error, success


def _member_route(guild_id: int) -> discord.http.Route:
    return discord.http.Route("PATCH", "/guilds/{guild_id}/members/@me", guild_id=guild_id)


async def _attachment_to_data_uri(attachment: discord.Attachment) -> str:
    data = await attachment.read()
    mime = attachment.content_type or "image/png"
    encoded = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{encoded}"


async def _user_has_premium_role(bot: commands.Bot, user_id: int) -> bool:
    if config.RE_GUILD_ID is None or config.PREMIUM_ROLE is None:
        return False
    guild = bot.get_guild(config.RE_GUILD_ID)
    if guild is None:
        return False
    member = guild.get_member(user_id)
    if member is None:
        try:
            member = await guild.fetch_member(user_id)
        except discord.HTTPException:
            return False
    return any(role.id == config.PREMIUM_ROLE for role in member.roles)


class Personalization(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def _has_bot_plus(self, interaction: discord.Interaction) -> bool:
        if await bot_plus.is_active(interaction.guild_id):
            return True
        return await _user_has_premium_role(self.bot, interaction.user.id)

    personalize_group = app_commands.Group(name="personalize", description="Customize how the bot appears on this server")
    botplus_group = app_commands.Group(name="botplus", description="[RE] Manage Bot+ access for servers")

    @personalize_group.command(name="name", description="Change the bot's nickname on this server (free)")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def name(self, interaction: discord.Interaction, nickname: str) -> None:
        try:
            await interaction.guild.me.edit(nick=nickname)
        except discord.HTTPException as exc:
            await interaction.response.send_message(view=error("Couldn't change nickname", str(exc)), ephemeral=True)
            return
        await interaction.response.send_message(view=success("Nickname updated", f"The bot is now known as **{nickname}** here."), ephemeral=True)

    @personalize_group.command(name="avatar", description="[Bot+] Change the bot's per-server avatar")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def avatar(self, interaction: discord.Interaction, image: discord.Attachment) -> None:
        if not await self._has_bot_plus(interaction):
            await interaction.response.send_message(view=error("Bot+ required", "Per-server avatars are a Bot+ feature. Ask RE staff to enable it for this server."), ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        data_uri = await _attachment_to_data_uri(image)
        try:
            await self.bot.http.request(_member_route(interaction.guild_id), json={"avatar": data_uri})
        except discord.HTTPException as exc:
            await interaction.followup.send(view=error("Couldn't change avatar", str(exc)), ephemeral=True)
            return
        await interaction.followup.send(view=success("Avatar updated", "The bot's server avatar has been changed."), ephemeral=True)

    @personalize_group.command(name="banner", description="[Bot+] Change the bot's per-server profile banner")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def banner(self, interaction: discord.Interaction, image: discord.Attachment) -> None:
        if not await self._has_bot_plus(interaction):
            await interaction.response.send_message(view=error("Bot+ required", "Per-server banners are a Bot+ feature. Ask RE staff to enable it for this server."), ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        data_uri = await _attachment_to_data_uri(image)
        try:
            await self.bot.http.request(_member_route(interaction.guild_id), json={"banner": data_uri})
        except discord.HTTPException as exc:
            await interaction.followup.send(view=error("Couldn't change banner", str(exc)), ephemeral=True)
            return
        await interaction.followup.send(view=success("Banner updated", "The bot's server banner has been changed."), ephemeral=True)

    @personalize_group.command(name="bio", description="[Bot+] Change the bot's per-server bio")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def bio(self, interaction: discord.Interaction, text: str) -> None:
        if not await self._has_bot_plus(interaction):
            await interaction.response.send_message(view=error("Bot+ required", "Per-server bios are a Bot+ feature. Ask RE staff to enable it for this server."), ephemeral=True)
            return
        try:
            await self.bot.http.request(_member_route(interaction.guild_id), json={"bio": text})
        except discord.HTTPException as exc:
            await interaction.response.send_message(view=error("Couldn't change bio", str(exc)), ephemeral=True)
            return
        await interaction.response.send_message(view=success("Bio updated", "The bot's server bio has been changed."), ephemeral=True)

    @botplus_group.command(name="grant", description="[RE] Grant a server Bot+ access")
    @is_re_guild()
    async def grant(self, interaction: discord.Interaction, server_id: str) -> None:
        await bot_plus.grant(int(server_id), interaction.user.id)
        await interaction.response.send_message(view=success("Bot+ granted", f"`{server_id}` now has Bot+ personalization access."), ephemeral=True)

    @botplus_group.command(name="revoke", description="[RE] Revoke a server's Bot+ access")
    @is_re_guild()
    async def revoke(self, interaction: discord.Interaction, server_id: str) -> None:
        revoked = await bot_plus.revoke(int(server_id))
        view = success("Bot+ revoked", f"`{server_id}` no longer has Bot+ access.") if revoked else error("Not found", f"`{server_id}` didn't have Bot+ access.")
        await interaction.response.send_message(view=view, ephemeral=True)

    async def cog_app_command_error(self, interaction: discord.Interaction, exc: app_commands.AppCommandError) -> None:
        if isinstance(exc, app_commands.MissingPermissions):
            await interaction.response.send_message(view=error("Missing permissions", "You need **Manage Server** to do this."), ephemeral=True)
            return
        if isinstance(exc, app_commands.CheckFailure):
            await interaction.response.send_message(view=error("Not allowed", str(exc) or "You can't use this command here."), ephemeral=True)
            return
        raise exc


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Personalization(bot))
