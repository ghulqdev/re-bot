import re

import discord
from discord import app_commands
from discord.ext import commands

import config
import core.blacklist as bl
from core.guild_settings import get_settings, set_toggle
from core.whitelist import is_whitelisted
from cogs.logging_config import send_log
from utils.components import error, log_entry, success

INVITE_RE = re.compile(r"(?:discord\.gg|discord(?:app)?\.com/invite)/([a-zA-Z0-9-]+)")


def is_re_guild():
    async def predicate(interaction: discord.Interaction) -> bool:
        if config.RE_GUILD_ID is None or interaction.guild_id != config.RE_GUILD_ID:
            raise app_commands.CheckFailure("This command can only be used in the RE guild.")
        return True

    return app_commands.check(predicate)


class Blacklist(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # ---------------------------------------------------------------- RE management

    blacklist_group = app_commands.Group(name="blacklist", description="Manage the global user/server blacklist (RE staff only)")

    @blacklist_group.command(name="adduser", description="[RE] Blacklist a user globally")
    @is_re_guild()
    async def add_user(self, interaction: discord.Interaction, user: discord.User, reason: str) -> None:
        added = await bl.add_user(user.id, reason, interaction.user.id)
        if not added:
            await interaction.response.send_message(view=error("Already blacklisted", f"{user} is already on the blacklist."), ephemeral=True)
            return
        await interaction.response.send_message(view=success("User blacklisted", f"{user} (`{user.id}`) added.\n**Reason:** {reason}"), ephemeral=True)

    @blacklist_group.command(name="removeuser", description="[RE] Remove a user from the global blacklist")
    @is_re_guild()
    async def remove_user(self, interaction: discord.Interaction, user: discord.User) -> None:
        removed = await bl.remove_user(user.id)
        view = success("User removed", f"{user} removed from the blacklist.") if removed else error("Not found", f"{user} isn't blacklisted.")
        await interaction.response.send_message(view=view, ephemeral=True)

    @blacklist_group.command(name="addserver", description="[RE] Blacklist a server globally")
    @is_re_guild()
    async def add_server(self, interaction: discord.Interaction, server_id: str, reason: str) -> None:
        guild_id = int(server_id)
        added = await bl.add_server(guild_id, reason, interaction.user.id)
        view = success("Server blacklisted", f"`{guild_id}` added.\n**Reason:** {reason}") if added else error("Already blacklisted", f"`{guild_id}` is already on the blacklist.")
        await interaction.response.send_message(view=view, ephemeral=True)

    @blacklist_group.command(name="removeserver", description="[RE] Remove a server from the global blacklist")
    @is_re_guild()
    async def remove_server(self, interaction: discord.Interaction, server_id: str) -> None:
        guild_id = int(server_id)
        removed = await bl.remove_server(guild_id)
        view = success("Server removed", f"`{guild_id}` removed from the blacklist.") if removed else error("Not found", f"`{guild_id}` isn't blacklisted.")
        await interaction.response.send_message(view=view, ephemeral=True)

    @blacklist_group.command(name="view", description="[RE] View blacklisted users/servers, optionally search by ID or reason")
    @app_commands.describe(type="Filter by type", query="Search by ID or reason text (optional)")
    @app_commands.choices(type=[
        app_commands.Choice(name="All", value="all"),
        app_commands.Choice(name="Users", value="user"),
        app_commands.Choice(name="Servers", value="server"),
    ])
    @is_re_guild()
    async def view(self, interaction: discord.Interaction, type: app_commands.Choice[str] | None = None, query: str | None = None) -> None:
        filter_value = type.value if type else "all"
        fields: list[tuple[str, str]] = []

        if filter_value in ("all", "user"):
            for record in await bl.list_users(query):
                fields.append((f"👤 User `{record['user_id']}`", f"{record['reason']}\n-# reported by <@{record['reported_by']}>"))

        if filter_value in ("all", "server"):
            for record in await bl.list_servers(query):
                fields.append((f"🛡️ Server `{record['guild_id']}`", f"{record['reason']}\n-# reported by <@{record['reported_by']}>"))

        if not fields:
            await interaction.response.send_message(view=error("No matches", "No blacklist entries matched."), ephemeral=True)
            return

        title = f"Blacklist ({len(fields)} shown)" + (f" • query: {query}" if query else "")
        await interaction.response.send_message(view=log_entry(title, fields[:25]), ephemeral=True)

    # ---------------------------------------------------------------- Public reporting

    report_group = app_commands.Group(name="report", description="Report a user or server to RE for review")

    @report_group.command(name="user", description="Report a user to RE for the global blacklist")
    async def report_user(self, interaction: discord.Interaction, user: discord.User, reason: str) -> None:
        report_id = await bl.add_report("user", user.id, reason, interaction.user.id)
        await interaction.response.send_message(
            view=success("Report submitted", f"Report #{report_id} for {user} (`{user.id}`) sent to RE for review."),
            ephemeral=True,
        )

    @report_group.command(name="server", description="Report a server to RE for the global blacklist")
    async def report_server(self, interaction: discord.Interaction, server_id: str, reason: str) -> None:
        guild_id = int(server_id)
        report_id = await bl.add_report("server", guild_id, reason, interaction.user.id)
        await interaction.response.send_message(
            view=success("Report submitted", f"Report #{report_id} for `{guild_id}` sent to RE for review."),
            ephemeral=True,
        )

    # ---------------------------------------------------------------- RE report review

    reports_group = app_commands.Group(name="reports", description="[RE] Review pending blacklist reports")

    @reports_group.command(name="list", description="[RE] List pending blacklist reports")
    @is_re_guild()
    async def list_reports(self, interaction: discord.Interaction) -> None:
        pending = await bl.list_pending_reports()
        if not pending:
            await interaction.response.send_message(view=success("No pending reports", "Queue is empty."), ephemeral=True)
            return
        fields = [(f"#{r['id']} • {r['target_type']} `{r['target_id']}`", f"{r['reason']}\n-# reported by <@{r['reported_by']}>") for r in pending[:10]]
        await interaction.response.send_message(view=log_entry("Pending reports", fields), ephemeral=True)

    @reports_group.command(name="accept", description="[RE] Accept a report and add its target to the blacklist")
    @is_re_guild()
    async def accept_report(self, interaction: discord.Interaction, report_id: int) -> None:
        pending = await bl.list_pending_reports()
        report = next((r for r in pending if r["id"] == report_id), None)
        if report is None:
            await interaction.response.send_message(view=error("Not found", f"No pending report #{report_id}."), ephemeral=True)
            return
        if report["target_type"] == "user":
            await bl.add_user(report["target_id"], report["reason"], interaction.user.id)
        else:
            await bl.add_server(report["target_id"], report["reason"], interaction.user.id)
        await bl.set_report_status(report_id, "accepted")
        await interaction.response.send_message(view=success("Report accepted", f"#{report_id} added to the blacklist."), ephemeral=True)

    @reports_group.command(name="reject", description="[RE] Reject a pending report")
    @is_re_guild()
    async def reject_report(self, interaction: discord.Interaction, report_id: int) -> None:
        await bl.set_report_status(report_id, "rejected")
        await interaction.response.send_message(view=success("Report rejected", f"#{report_id} marked as rejected."), ephemeral=True)

    # ---------------------------------------------------------------- Per-guild toggles

    protection_group = app_commands.Group(name="protection", description="Configure blacklist enforcement on this server")

    @protection_group.command(name="check", description="Check whether this server has global blacklist enforcement enabled")
    async def check(self, interaction: discord.Interaction) -> None:
        settings = await get_settings(interaction.guild_id)
        user_state = "✅ Enabled" if settings.get("blacklist_user_enabled", True) else "❌ Disabled"
        server_state = "✅ Enabled" if settings.get("blacklist_server_enabled", True) else "❌ Disabled"
        await interaction.response.send_message(
            view=log_entry(
                "🛡️ Blacklist protection status",
                [("User blacklist", user_state), ("Server blacklist", server_state)],
            ),
            ephemeral=True,
        )

    @protection_group.command(name="toggle", description="Enable/disable global blacklist enforcement on this server")
    @app_commands.describe(option="Which blacklist to toggle", enabled="Turn it on or off")
    @app_commands.choices(option=[app_commands.Choice(name="User blacklist", value="user"), app_commands.Choice(name="Server blacklist", value="server")])
    @app_commands.checks.has_permissions(manage_guild=True)
    async def toggle(self, interaction: discord.Interaction, option: app_commands.Choice[str], enabled: bool) -> None:
        key = "blacklist_user_enabled" if option.value == "user" else "blacklist_server_enabled"
        await set_toggle(interaction.guild_id, key, enabled)
        state = "enabled" if enabled else "disabled"
        await interaction.response.send_message(view=success("Setting updated", f"{option.name} enforcement {state}."), ephemeral=True)

    # ---------------------------------------------------------------- Enforcement listeners

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        if member.bot:
            return
        settings = await get_settings(member.guild.id)
        if not settings.get("blacklist_user_enabled", True):
            return
        if await is_whitelisted(member.guild.id, "user", member.id):
            return
        record = await bl.get_user(member.id)
        if record is None:
            return
        try:
            await member.guild.ban(member, reason=f"Globally blacklisted: {record['reason']}")
        except discord.HTTPException:
            return
        await send_log(
            self.bot,
            member.guild.id,
            log_entry(
                "🚫 Blacklisted user banned on join",
                [("User", f"{member} (`{member.id}`)"), ("Reason", record["reason"])],
            ),
        )

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        match = INVITE_RE.search(message.content)
        if not match:
            return
        settings = await get_settings(message.guild.id)
        if not settings.get("blacklist_server_enabled", True):
            return
        try:
            invite = await self.bot.fetch_invite(match.group(1))
        except discord.HTTPException:
            return
        invited_guild_id = invite.guild.id if invite.guild else None
        if invited_guild_id is None:
            return
        if await is_whitelisted(message.guild.id, "server", invited_guild_id):
            return
        record = await bl.get_server(invited_guild_id)
        if record is None:
            return
        try:
            await message.delete()
        except discord.HTTPException:
            pass
        await send_log(
            self.bot,
            message.guild.id,
            log_entry(
                "🚫 Blacklisted server invite removed",
                [
                    ("Posted by", f"{message.author} (`{message.author.id}`)"),
                    ("Invited server", f"{invite.guild.name} (`{invited_guild_id}`)"),
                    ("Reason", record["reason"]),
                ],
            ),
        )

    async def cog_app_command_error(self, interaction: discord.Interaction, exc: app_commands.AppCommandError) -> None:
        if isinstance(exc, app_commands.CheckFailure):
            await interaction.response.send_message(view=error("Not allowed", str(exc) or "You can't use this command here."), ephemeral=True)
            return
        raise exc


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Blacklist(bot))
