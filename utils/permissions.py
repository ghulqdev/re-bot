from __future__ import annotations

import discord
from discord import app_commands

import core.staff as staff


class NotStaff(app_commands.CheckFailure):
    pass


def staff_or_manage_guild():
    """Allow members with Manage Server or a configured staff role (see /staffroles)."""

    async def predicate(interaction: discord.Interaction) -> bool:
        if not isinstance(interaction.user, discord.Member):
            raise NotStaff("This command can only be used in a server.")
        if await staff.is_staff(interaction.user):
            return True
        raise NotStaff("You need **Manage Server** or a staff role to do this.")

    return app_commands.check(predicate)
