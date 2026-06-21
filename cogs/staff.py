import discord
from discord import app_commands
from discord.ext import commands

import core.staff as staff
from utils.components import error

STAFF_COLOR = 0x5865F2


class StaffRoleSelect(discord.ui.RoleSelect):
    def __init__(self, current: list[int]) -> None:
        super().__init__(placeholder="Choose this server's staff roles", min_values=0, max_values=25)
        self._current = current

    async def callback(self, interaction: discord.Interaction) -> None:
        role_ids = [role.id for role in self.values]
        await staff.set_roles(interaction.guild_id, role_ids, interaction.user.id)
        description = "\n".join(f"<@&{rid}>" for rid in role_ids) or "No staff roles set."
        await interaction.response.edit_message(view=StaffRoleView(role_ids, description))


class StaffRoleView(discord.ui.LayoutView):
    def __init__(self, current_role_ids: list[int], description: str | None = None) -> None:
        super().__init__(timeout=None)
        body = description or ("\n".join(f"<@&{rid}>" for rid in current_role_ids) or "No staff roles set.")
        container = discord.ui.Container(
            discord.ui.TextDisplay("### 🛠️ Staff roles"),
            discord.ui.TextDisplay("Members with any of these roles (or Manage Server) can use staff commands like tickets, applications, and giveaways."),
            discord.ui.TextDisplay(body),
            discord.ui.ActionRow(StaffRoleSelect(current_role_ids)),
            accent_color=STAFF_COLOR,
        )
        self.add_item(container)


class Staff(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="staffroles", description="Configure which roles count as staff on this server")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def staffroles(self, interaction: discord.Interaction) -> None:
        current = await staff.get_role_ids(interaction.guild_id)
        await interaction.response.send_message(view=StaffRoleView(current), ephemeral=True)

    async def cog_app_command_error(self, interaction: discord.Interaction, exc: app_commands.AppCommandError) -> None:
        if isinstance(exc, app_commands.MissingPermissions):
            await interaction.response.send_message(view=error("Missing permissions", "You need **Manage Server** to do this."), ephemeral=True)
            return
        raise exc


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Staff(bot))
