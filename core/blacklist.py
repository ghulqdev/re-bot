from __future__ import annotations

from core.database import db


async def get_user(user_id: int) -> dict | None:
    return await db.fetchone("SELECT * FROM blacklisted_users WHERE user_id = %s", user_id)


async def get_server(guild_id: int) -> dict | None:
    return await db.fetchone("SELECT * FROM blacklisted_servers WHERE guild_id = %s", guild_id)


async def add_user(user_id: int, reason: str, reported_by: int) -> bool:
    if await get_user(user_id) is not None:
        return False
    await db.execute(
        "INSERT INTO blacklisted_users (user_id, reason, reported_by) VALUES (%s, %s, %s)",
        user_id,
        reason,
        reported_by,
    )
    return True


async def remove_user(user_id: int) -> bool:
    if await get_user(user_id) is None:
        return False
    await db.execute("DELETE FROM blacklisted_users WHERE user_id = %s", user_id)
    return True


async def add_server(guild_id: int, reason: str, reported_by: int) -> bool:
    if await get_server(guild_id) is not None:
        return False
    await db.execute(
        "INSERT INTO blacklisted_servers (guild_id, reason, reported_by) VALUES (%s, %s, %s)",
        guild_id,
        reason,
        reported_by,
    )
    return True


async def remove_server(guild_id: int) -> bool:
    if await get_server(guild_id) is None:
        return False
    await db.execute("DELETE FROM blacklisted_servers WHERE guild_id = %s", guild_id)
    return True


async def list_users(search: str | None = None, limit: int = 25) -> list[dict]:
    if search:
        like = f"%{search}%"
        return await db.fetchall(
            "SELECT * FROM blacklisted_users WHERE CAST(user_id AS CHAR) LIKE %s OR reason LIKE %s "
            "ORDER BY added_at DESC LIMIT %s",
            like,
            like,
            limit,
        )
    return await db.fetchall("SELECT * FROM blacklisted_users ORDER BY added_at DESC LIMIT %s", limit)


async def list_servers(search: str | None = None, limit: int = 25) -> list[dict]:
    if search:
        like = f"%{search}%"
        return await db.fetchall(
            "SELECT * FROM blacklisted_servers WHERE CAST(guild_id AS CHAR) LIKE %s OR reason LIKE %s "
            "ORDER BY added_at DESC LIMIT %s",
            like,
            like,
            limit,
        )
    return await db.fetchall("SELECT * FROM blacklisted_servers ORDER BY added_at DESC LIMIT %s", limit)


async def add_report(target_type: str, target_id: int, reason: str, reported_by: int) -> int:
    return await db.execute(
        "INSERT INTO blacklist_reports (target_type, target_id, reason, reported_by) VALUES (%s, %s, %s, %s)",
        target_type,
        target_id,
        reason,
        reported_by,
    )


async def list_pending_reports() -> list[dict]:
    return await db.fetchall(
        "SELECT * FROM blacklist_reports WHERE status = 'pending' ORDER BY created_at"
    )


async def set_report_status(report_id: int, status: str) -> None:
    await db.execute("UPDATE blacklist_reports SET status = %s WHERE id = %s", status, report_id)
