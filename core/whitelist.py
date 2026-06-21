from __future__ import annotations

from core.database import db


async def is_whitelisted(guild_id: int, entity_type: str, entity_id: int) -> bool:
    row = await db.fetchone(
        "SELECT 1 FROM whitelist WHERE guild_id = %s AND entity_type = %s AND entity_id = %s",
        guild_id,
        entity_type,
        entity_id,
    )
    return row is not None


async def add(guild_id: int, entity_type: str, entity_id: int, added_by: int) -> bool:
    if await is_whitelisted(guild_id, entity_type, entity_id):
        return False
    await db.execute(
        "INSERT INTO whitelist (guild_id, entity_type, entity_id, added_by) VALUES (%s, %s, %s, %s)",
        guild_id,
        entity_type,
        entity_id,
        added_by,
    )
    return True


async def remove(guild_id: int, entity_type: str, entity_id: int) -> bool:
    row = await db.fetchone(
        "SELECT 1 FROM whitelist WHERE guild_id = %s AND entity_type = %s AND entity_id = %s",
        guild_id,
        entity_type,
        entity_id,
    )
    if row is None:
        return False
    await db.execute(
        "DELETE FROM whitelist WHERE guild_id = %s AND entity_type = %s AND entity_id = %s",
        guild_id,
        entity_type,
        entity_id,
    )
    return True


async def list_for_guild(guild_id: int) -> list[dict]:
    return await db.fetchall(
        "SELECT entity_type, entity_id, added_by, added_at FROM whitelist WHERE guild_id = %s ORDER BY added_at",
        guild_id,
    )
