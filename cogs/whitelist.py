import discord
from discord import app_commands
from discord.ext import commands

import core.whitelist as wl
from utils.components import error, log_entry, success

OPTION_CHOICES = [
    app_commands.Choice(name="User", value="user"),
    app_commands.Choice(name="Server", value="server"),
]


class Whitelist(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    whitelist_group = app_commands.Group(name="whitelist", description="Exempt a user or server from this server's global blacklist enforcement")

    @whitelist_group.command(name="add", description="Whitelist a user or server on this server")
    @app_commands.describe(option="Whitelist a user or a server", value="The user ID or server ID to whitelist")
    @app_commands.choices(option=OPTION_CHOICES)
    @app_commands.checks.has_permissions(manage_guild=True)
    async def add(self, interaction: discord.Interaction, option: app_commands.Choice[str], value: str) -> None:
        try:
            entity_id = int(value)
        except ValueError:
            await interaction.response.send_message(view=error("Invalid ID", "`value` must be a numeric ID."), ephemeral=True)
            return
        added = await wl.add(interaction.guild_id, option.value, entity_id, interaction.user.id)
        view = success("Whitelisted", f"{option.name} `{entity_id}` is now exempt from blacklist enforcement on this server.") if added else error("Already whitelisted", f"{option.name} `{entity_id}` is already whitelisted here.")
        await interaction.response.send_message(view=view, ephemeral=True)

    @whitelist_group.command(name="remove", description="Remove a user or server from this server's whitelist")
    @app_commands.choices(option=OPTION_CHOICES)
    @app_commands.checks.has_permissions(manage_guild=True)
    async def remove(self, interaction: discord.Interaction, option: app_commands.Choice[str], value: str) -> None:
        try:
            entity_id = int(value)
        except ValueError:
            await interaction.response.send_message(view=error("Invalid ID", "`value` must be a numeric ID."), ephemeral=True)
            return
        removed = await wl.remove(interaction.guild_id, option.value, entity_id)
        view = success("Removed", f"{option.name} `{entity_id}` removed from this server's whitelist.") if removed else error("Not found", f"{option.name} `{entity_id}` wasn't whitelisted here.")
        await interaction.response.send_message(view=view, ephemeral=True)

    @whitelist_group.command(name="list", description="List this server's whitelisted users and servers")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def list_whitelist(self, interaction: discord.Interaction) -> None:
        entries = await wl.list_for_guild(interaction.guild_id)
        if not entries:
            await interaction.response.send_message(view=success("Whitelist empty", "No users or servers are whitelisted here."), ephemeral=True)
            return
        fields = [(f"{e['entity_type'].title()} `{e['entity_id']}`", f"-# added by <@{e['added_by']}>") for e in entries[:20]]
        await interaction.response.send_message(view=log_entry("Server whitelist", fields), ephemeral=True)

    async def cog_app_command_error(self, interaction: discord.Interaction, exc: app_commands.AppCommandError) -> None:
        if isinstance(exc, app_commands.MissingPermissions):
            await interaction.response.send_message(view=error("Missing permissions", "You need **Manage Server** to do this."), ephemeral=True)
            return
        raise exc


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Whitelist(bot))
