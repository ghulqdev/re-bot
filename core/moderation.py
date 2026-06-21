from __future__ import annotations

from core.database import db


async def add_case(
    guild_id: int,
    user_id: int,
    moderator_id: int,
    action: str,
    reason: str,
    duration_seconds: int | None = None,
) -> int:
    return await db.execute(
        "INSERT INTO mod_cases (guild_id, user_id, moderator_id, action, reason, duration_seconds) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        guild_id,
        user_id,
        moderator_id,
        action,
        reason,
        duration_seconds,
    )


async def get_case(guild_id: int, case_id: int) -> dict | None:
    return await db.fetchone(
        "SELECT * FROM mod_cases WHERE guild_id = %s AND id = %s", guild_id, case_id
    )


async def list_cases_for_user(guild_id: int, user_id: int) -> list[dict]:
    return await db.fetchall(
        "SELECT * FROM mod_cases WHERE guild_id = %s AND user_id = %s ORDER BY created_at DESC",
        guild_id,
        user_id,
    )
