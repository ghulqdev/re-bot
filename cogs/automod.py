import discord
from discord import app_commands
from discord.ext import commands

import core.automod as am
from cogs.logging_config import send_log
from core.default_wordlist import DEFAULT_BLACKLIST
from utils.components import error, log_entry, success
from utils.text_filter import find_match


class Automod(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    automod_group = app_commands.Group(name="automod", description="Configure the automatic slur/word filter")
    word_group = app_commands.Group(name="word", parent=automod_group, description="Manage this server's custom blacklisted words")

    @automod_group.command(name="toggle", description="Enable or disable the automod word filter on this server")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def toggle(self, interaction: discord.Interaction, enabled: bool) -> None:
        await am.set_enabled(interaction.guild_id, enabled)
        state = "enabled" if enabled else "disabled"
        await interaction.response.send_message(view=success("Automod updated", f"Word filter {state}."), ephemeral=True)

    @automod_group.command(name="defaultlist", description="Enable or disable the built-in default slur blacklist")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def defaultlist(self, interaction: discord.Interaction, enabled: bool) -> None:
        await am.set_use_default_list(interaction.guild_id, enabled)
        state = "enabled" if enabled else "disabled"
        await interaction.response.send_message(view=success("Default list updated", f"Built-in slur blacklist {state}."), ephemeral=True)

    @automod_group.command(name="status", description="Check whether automod is enabled on this server")
    async def status(self, interaction: discord.Interaction) -> None:
        settings = await am.get_settings(interaction.guild_id)
        custom_count = len(await am.list_words(interaction.guild_id))
        fields = [
            ("Automod", "✅ Enabled" if settings["enabled"] else "❌ Disabled"),
            ("Default slur list", "✅ Enabled" if settings["use_default_list"] else "❌ Disabled"),
            ("Custom words", str(custom_count)),
        ]
        await interaction.response.send_message(view=log_entry("Automod status", fields, color=0x5865F2))

    @word_group.command(name="add", description="Add a word to this server's custom blacklist")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def word_add(self, interaction: discord.Interaction, word: str) -> None:
        added = await am.add_word(interaction.guild_id, word, interaction.user.id)
        view = success("Word added", f"`{word.lower()}` added to the blacklist.") if added else error("Already blacklisted", f"`{word.lower()}` is already on the list.")
        await interaction.response.send_message(view=view, ephemeral=True)

    @word_group.command(name="remove", description="Remove a word from this server's custom blacklist")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def word_remove(self, interaction: discord.Interaction, word: str) -> None:
        removed = await am.remove_word(interaction.guild_id, word)
        view = success("Word removed", f"`{word.lower()}` removed from the blacklist.") if removed else error("Not found", f"`{word.lower()}` isn't on the list.")
        await interaction.response.send_message(view=view, ephemeral=True)

    @word_group.command(name="list", description="List this server's custom blacklisted words")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def word_list(self, interaction: discord.Interaction) -> None:
        words = await am.list_words(interaction.guild_id)
        if not words:
            await interaction.response.send_message(view=success("No custom words", "No custom words have been added yet."), ephemeral=True)
            return
        await interaction.response.send_message(view=success("Custom blacklist", ", ".join(f"`{w}`" for w in words)), ephemeral=True)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        settings = await am.get_settings(message.guild.id)
        if not settings["enabled"]:
            return

        words = list(await am.list_words(message.guild.id))
        if settings["use_default_list"]:
            words += DEFAULT_BLACKLIST
        if not words:
            return

        match = find_match(message.content, words)
        if match is None:
            return

        try:
            await message.delete()
        except discord.HTTPException:
            pass

        await send_log(
            self.bot,
            message.guild.id,
            log_entry(
                "🤬 Automod removed a message",
                [("Author", f"{message.author} (`{message.author.id}`)"), ("Channel", message.channel.mention), ("Matched", f"`{match}`")],
            ),
        )

    async def cog_app_command_error(self, interaction: discord.Interaction, exc: app_commands.AppCommandError) -> None:
        if isinstance(exc, app_commands.MissingPermissions):
            await interaction.response.send_message(view=error("Missing permissions", "You need **Manage Server** to do this."), ephemeral=True)
            return
        raise exc


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Automod(bot))
