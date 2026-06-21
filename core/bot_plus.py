from __future__ import annotations

import datetime

from core.database import db


async def is_active(guild_id: int) -> bool:
    row = await db.fetchone(
        "SELECT expires_at FROM bot_plus WHERE guild_id = %s "
        "AND (expires_at IS NULL OR expires_at > UTC_TIMESTAMP())",
        guild_id,
    )
    return row is not None


async def grant(guild_id: int, granted_by: int, expires_at: datetime.datetime | None = None) -> None:
    await db.execute(
        "INSERT INTO bot_plus (guild_id, granted_by, expires_at) VALUES (%s, %s, %s) "
        "ON DUPLICATE KEY UPDATE granted_by = %s, expires_at = %s",
        guild_id,
        granted_by,
        expires_at,
        granted_by,
        expires_at,
    )


async def revoke(guild_id: int) -> bool:
    row = await db.fetchone("SELECT 1 FROM bot_plus WHERE guild_id = %s", guild_id)
    if row is None:
        return False
    await db.execute("DELETE FROM bot_plus WHERE guild_id = %s", guild_id)
    return True
