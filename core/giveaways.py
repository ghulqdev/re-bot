from __future__ import annotations

import datetime

from core.database import db


async def create(
    guild_id: int,
    channel_id: int,
    host_id: int,
    prize: str,
    winner_count: int,
    ends_at: datetime.datetime,
    required_role_id: int | None,
    color: int | None = None,
    image_url: str | None = None,
    thumbnail_url: str | None = None,
) -> int:
    return await db.execute(
        "INSERT INTO giveaways (guild_id, channel_id, host_id, prize, winner_count, ends_at, required_role_id, "
        "color, image_url, thumbnail_url) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        guild_id,
        channel_id,
        host_id,
        prize,
        winner_count,
        ends_at,
        required_role_id,
        color,
        image_url,
        thumbnail_url,
    )


async def set_message(giveaway_id: int, message_id: int) -> None:
    await db.execute("UPDATE giveaways SET message_id = %s WHERE id = %s", message_id, giveaway_id)


async def get(giveaway_id: int) -> dict | None:
    return await db.fetchone("SELECT * FROM giveaways WHERE id = %s", giveaway_id)


async def get_by_message(message_id: int) -> dict | None:
    return await db.fetchone("SELECT * FROM giveaways WHERE message_id = %s", message_id)


async def active_giveaways() -> list[dict]:
    return await db.fetchall("SELECT * FROM giveaways WHERE ended = FALSE")


async def due_giveaways() -> list[dict]:
    return await db.fetchall("SELECT * FROM giveaways WHERE ended = FALSE AND ends_at <= UTC_TIMESTAMP()")


async def mark_ended(giveaway_id: int) -> None:
    await db.execute("UPDATE giveaways SET ended = TRUE WHERE id = %s", giveaway_id)


async def add_entry(giveaway_id: int, user_id: int) -> bool:
    existing = await db.fetchone(
        "SELECT 1 FROM giveaway_entries WHERE giveaway_id = %s AND user_id = %s", giveaway_id, user_id
    )
    if existing is not None:
        return False
    await db.execute(
        "INSERT INTO giveaway_entries (giveaway_id, user_id) VALUES (%s, %s)", giveaway_id, user_id
    )
    return True


async def entry_count(giveaway_id: int) -> int:
    row = await db.fetchone(
        "SELECT COUNT(*) AS c FROM giveaway_entries WHERE giveaway_id = %s", giveaway_id
    )
    return row["c"] if row else 0


async def entrant_ids(giveaway_id: int) -> list[int]:
    rows = await db.fetchall(
        "SELECT user_id FROM giveaway_entries WHERE giveaway_id = %s", giveaway_id
    )
    return [r["user_id"] for r in rows]


# ---------------------------------------------------------------- Bonus entry roles


async def add_bonus_role(giveaway_id: int, role_id: int, bonus_entries: int) -> None:
    await db.execute(
        "INSERT INTO giveaway_bonus_roles (giveaway_id, role_id, bonus_entries) VALUES (%s, %s, %s)",
        giveaway_id,
        role_id,
        bonus_entries,
    )


async def get_bonus_roles(giveaway_id: int) -> list[dict]:
    return await db.fetchall(
        "SELECT role_id, bonus_entries FROM giveaway_bonus_roles WHERE giveaway_id = %s", giveaway_id
    )


# ---------------------------------------------------------------- Templates


async def save_template(
    guild_id: int,
    name: str,
    prize: str,
    winner_count: int,
    required_role_id: int | None,
    color: int | None,
    image_url: str | None,
    thumbnail_url: str | None,
    created_by: int,
) -> int:
    return await db.execute(
        "INSERT INTO giveaway_templates (guild_id, name, prize, winner_count, required_role_id, color, "
        "image_url, thumbnail_url, created_by) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE prize = VALUES(prize), winner_count = VALUES(winner_count), "
        "required_role_id = VALUES(required_role_id), color = VALUES(color), image_url = VALUES(image_url), "
        "thumbnail_url = VALUES(thumbnail_url), created_by = VALUES(created_by)",
        guild_id,
        name,
        prize,
        winner_count,
        required_role_id,
        color,
        image_url,
        thumbnail_url,
        created_by,
    )


async def get_template(guild_id: int, name: str) -> dict | None:
    return await db.fetchone(
        "SELECT * FROM giveaway_templates WHERE guild_id = %s AND name = %s", guild_id, name
    )


async def list_templates(guild_id: int) -> list[dict]:
    return await db.fetchall(
        "SELECT * FROM giveaway_templates WHERE guild_id = %s ORDER BY name", guild_id
    )


async def delete_template(guild_id: int, name: str) -> bool:
    if await get_template(guild_id, name) is None:
        return False
    await db.execute("DELETE FROM giveaway_templates WHERE guild_id = %s AND name = %s", guild_id, name)
    return True
