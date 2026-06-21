from __future__ import annotations

from core.database import db


async def get_role_ids(guild_id: int) -> list[int]:
    rows = await db.fetchall("SELECT role_id FROM staff_roles WHERE guild_id = %s", guild_id)
    return [r["role_id"] for r in rows]


async def add_role(guild_id: int, role_id: int, added_by: int) -> bool:
    if role_id in await get_role_ids(guild_id):
        return False
    await db.execute(
        "INSERT INTO staff_roles (guild_id, role_id, added_by) VALUES (%s, %s, %s)", guild_id, role_id, added_by
    )
    return True


async def remove_role(guild_id: int, role_id: int) -> bool:
    if role_id not in await get_role_ids(guild_id):
        return False
    await db.execute("DELETE FROM staff_roles WHERE guild_id = %s AND role_id = %s", guild_id, role_id)
    return True


async def set_roles(guild_id: int, role_ids: list[int], set_by: int) -> None:
    await db.execute("DELETE FROM staff_roles WHERE guild_id = %s", guild_id)
    for role_id in role_ids:
        await db.execute(
            "INSERT INTO staff_roles (guild_id, role_id, added_by) VALUES (%s, %s, %s)", guild_id, role_id, set_by
        )


async def is_staff(member) -> bool:
    if member.guild_permissions.manage_guild:
        return True
    staff_role_ids = set(await get_role_ids(member.guild.id))
    return any(role.id in staff_role_ids for role in member.roles)
