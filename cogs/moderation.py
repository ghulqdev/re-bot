import datetime

import discord
from discord import app_commands
from discord.ext import commands

import core.moderation as mod
from cogs.logging_config import send_log
from utils.components import error, log_entry, success
from utils.duration import humanize, parse_duration


def _hierarchy_error(interaction: discord.Interaction, target: discord.Member) -> str | None:
    if target.id == interaction.user.id:
        return "You can't moderate yourself."
    if target.id == interaction.client.user.id:
        return "I can't moderate myself."
    if interaction.guild.owner_id == target.id:
        return "You can't moderate the server owner."
    if interaction.guild.owner_id != interaction.user.id and target.top_role >= interaction.user.top_role:
        return "You can't moderate someone with an equal or higher role than you."
    if target.top_role >= interaction.guild.me.top_role:
        return "I don't have a high enough role to moderate this member."
    return None


class Moderation(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="warn", description="Warn a member")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warn(self, interaction: discord.Interaction, member: discord.Member, reason: str) -> None:
        issue = _hierarchy_error(interaction, member)
        if issue:
            await interaction.response.send_message(view=error("Can't do that", issue), ephemeral=True)
            return
        case_id = await mod.add_case(interaction.guild_id, member.id, interaction.user.id, "warn", reason)
        await self._log(interaction, "⚠️ Member warned", member, reason, case_id)
        await interaction.response.send_message(view=success("Member warned", f"{member.mention} warned. Case #{case_id}."), ephemeral=True)
        try:
            await member.send(view=error(f"You were warned in {interaction.guild.name}", reason))
        except discord.HTTPException:
            pass

    @app_commands.command(name="kick", description="Kick a member")
    @app_commands.checks.has_permissions(kick_members=True)
    async def kick(self, interaction: discord.Interaction, member: discord.Member, reason: str) -> None:
        issue = _hierarchy_error(interaction, member)
        if issue:
            await interaction.response.send_message(view=error("Can't do that", issue), ephemeral=True)
            return
        try:
            await member.kick(reason=reason)
        except discord.HTTPException as exc:
            await interaction.response.send_message(view=error("Kick failed", str(exc)), ephemeral=True)
            return
        case_id = await mod.add_case(interaction.guild_id, member.id, interaction.user.id, "kick", reason)
        await self._log(interaction, "👢 Member kicked", member, reason, case_id)
        await interaction.response.send_message(view=success("Member kicked", f"{member.mention} kicked. Case #{case_id}."), ephemeral=True)

    @app_commands.command(name="ban", description="Ban a user")
    @app_commands.describe(delete_message_days="Days of message history to delete (0-7)")
    @app_commands.checks.has_permissions(ban_members=True)
    async def ban(self, interaction: discord.Interaction, user: discord.User, reason: str, delete_message_days: app_commands.Range[int, 0, 7] = 0) -> None:
        member = interaction.guild.get_member(user.id)
        if member is not None:
            issue = _hierarchy_error(interaction, member)
            if issue:
                await interaction.response.send_message(view=error("Can't do that", issue), ephemeral=True)
                return
        try:
            await interaction.guild.ban(user, reason=reason, delete_message_seconds=delete_message_days * 86400)
        except discord.HTTPException as exc:
            await interaction.response.send_message(view=error("Ban failed", str(exc)), ephemeral=True)
            return
        case_id = await mod.add_case(interaction.guild_id, user.id, interaction.user.id, "ban", reason)
        await self._log(interaction, "🔨 User banned", user, reason, case_id)
        await interaction.response.send_message(view=success("User banned", f"{user.mention} banned. Case #{case_id}."), ephemeral=True)

    @app_commands.command(name="unban", description="Unban a user by ID")
    @app_commands.checks.has_permissions(ban_members=True)
    async def unban(self, interaction: discord.Interaction, user_id: str, reason: str) -> None:
        try:
            uid = int(user_id)
        except ValueError:
            await interaction.response.send_message(view=error("Invalid ID", "`user_id` must be numeric."), ephemeral=True)
            return
        try:
            await interaction.guild.unban(discord.Object(id=uid), reason=reason)
        except discord.HTTPException as exc:
            await interaction.response.send_message(view=error("Unban failed", str(exc)), ephemeral=True)
            return
        case_id = await mod.add_case(interaction.guild_id, uid, interaction.user.id, "unban", reason)
        await self._log(interaction, "🔓 User unbanned", None, reason, case_id, target_id=uid)
        await interaction.response.send_message(view=success("User unbanned", f"`{uid}` unbanned. Case #{case_id}."), ephemeral=True)

    @app_commands.command(name="timeout", description="Timeout a member")
    @app_commands.describe(duration="e.g. 10m, 1h, 1d (max 28d)")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def timeout(self, interaction: discord.Interaction, member: discord.Member, duration: str, reason: str) -> None:
        issue = _hierarchy_error(interaction, member)
        if issue:
            await interaction.response.send_message(view=error("Can't do that", issue), ephemeral=True)
            return
        seconds = parse_duration(duration)
        if seconds is None or seconds <= 0:
            await interaction.response.send_message(view=error("Invalid duration", "Use something like `10m`, `1h`, `1d`."), ephemeral=True)
            return
        seconds = min(seconds, 28 * 86400)
        try:
            await member.timeout(datetime.timedelta(seconds=seconds), reason=reason)
        except discord.HTTPException as exc:
            await interaction.response.send_message(view=error("Timeout failed", str(exc)), ephemeral=True)
            return
        case_id = await mod.add_case(interaction.guild_id, member.id, interaction.user.id, "timeout", reason, seconds)
        await self._log(interaction, "⏳ Member timed out", member, f"{reason} (for {humanize(seconds)})", case_id)
        await interaction.response.send_message(view=success("Member timed out", f"{member.mention} timed out for {humanize(seconds)}. Case #{case_id}."), ephemeral=True)

    @app_commands.command(name="untimeout", description="Remove a member's timeout")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def untimeout(self, interaction: discord.Interaction, member: discord.Member, reason: str) -> None:
        try:
            await member.timeout(None, reason=reason)
        except discord.HTTPException as exc:
            await interaction.response.send_message(view=error("Failed", str(exc)), ephemeral=True)
            return
        case_id = await mod.add_case(interaction.guild_id, member.id, interaction.user.id, "untimeout", reason)
        await self._log(interaction, "✅ Timeout removed", member, reason, case_id)
        await interaction.response.send_message(view=success("Timeout removed", f"{member.mention}'s timeout cleared. Case #{case_id}."), ephemeral=True)

    @app_commands.command(name="purge", description="Bulk delete recent messages in this channel")
    @app_commands.describe(amount="How many messages to delete (1-100)", member="Only delete messages from this member")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def purge(self, interaction: discord.Interaction, amount: app_commands.Range[int, 1, 100], member: discord.Member | None = None) -> None:
        await interaction.response.defer(ephemeral=True)
        check = (lambda m: m.author.id == member.id) if member else None
        deleted = await interaction.channel.purge(limit=amount, check=check)
        case_id = await mod.add_case(interaction.guild_id, member.id if member else interaction.user.id, interaction.user.id, "purge", f"Purged {len(deleted)} messages in #{interaction.channel}")
        await self._log(interaction, "🧹 Messages purged", member, f"{len(deleted)} messages deleted in {interaction.channel.mention}", case_id)
        await interaction.followup.send(view=success("Purged", f"Deleted {len(deleted)} messages."), ephemeral=True)

    @app_commands.command(name="cases", description="List moderation cases for a user")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def cases(self, interaction: discord.Interaction, user: discord.User) -> None:
        records = await mod.list_cases_for_user(interaction.guild_id, user.id)
        if not records:
            await interaction.response.send_message(view=success("No cases", f"{user} has no moderation history here."), ephemeral=True)
            return
        fields = [(f"#{r['id']} • {r['action']}", f"{r['reason']}\n-# by <@{r['moderator_id']}>") for r in records[:10]]
        await interaction.response.send_message(view=log_entry(f"Cases for {user}", fields), ephemeral=True)

    async def _log(self, interaction: discord.Interaction, title: str, target, reason: str, case_id: int, target_id: int | None = None) -> None:
        target_field = f"{target} (`{target.id}`)" if target is not None else f"`{target_id}`"
        await send_log(
            self.bot,
            interaction.guild_id,
            log_entry(title, [("Case", f"#{case_id}"), ("Target", target_field), ("Moderator", f"{interaction.user}"), ("Reason", reason)]),
        )

    async def cog_app_command_error(self, interaction: discord.Interaction, exc: app_commands.AppCommandError) -> None:
        if isinstance(exc, app_commands.MissingPermissions):
            await interaction.response.send_message(view=error("Missing permissions", "You don't have permission to do that."), ephemeral=True)
            return
        raise exc


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Moderation(bot))
