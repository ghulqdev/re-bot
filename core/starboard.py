from __future__ import annotations

from core.database import db


async def get_settings(guild_id: int) -> dict | None:
    return await db.fetchone("SELECT * FROM starboard_settings WHERE guild_id = %s", guild_id)


async def configure(guild_id: int, channel_id: int, emoji: str, threshold: int) -> None:
    await db.execute(
        "INSERT INTO starboard_settings (guild_id, channel_id, emoji, threshold, enabled) "
        "VALUES (%s, %s, %s, %s, TRUE) "
        "ON DUPLICATE KEY UPDATE channel_id = %s, emoji = %s, threshold = %s, enabled = TRUE",
        guild_id,
        channel_id,
        emoji,
        threshold,
        channel_id,
        emoji,
        threshold,
    )


async def set_enabled(guild_id: int, enabled: bool) -> bool:
    settings = await get_settings(guild_id)
    if settings is None:
        return False
    await db.execute("UPDATE starboard_settings SET enabled = %s WHERE guild_id = %s", enabled, guild_id)
    return True


async def get_post(source_message_id: int) -> dict | None:
    return await db.fetchone(
        "SELECT * FROM starboard_posts WHERE source_message_id = %s", source_message_id
    )


async def create_post(guild_id: int, source_message_id: int, source_channel_id: int, starboard_message_id: int, star_count: int) -> None:
    await db.execute(
        "INSERT INTO starboard_posts (guild_id, source_message_id, source_channel_id, starboard_message_id, star_count) "
        "VALUES (%s, %s, %s, %s, %s)",
        guild_id,
        source_message_id,
        source_channel_id,
        starboard_message_id,
        star_count,
    )


async def update_star_count(source_message_id: int, star_count: int) -> None:
    await db.execute(
        "UPDATE starboard_posts SET star_count = %s WHERE source_message_id = %s", star_count, source_message_id
    )


async def delete_post(source_message_id: int) -> None:
    await db.execute("DELETE FROM starboard_posts WHERE source_message_id = %s", source_message_id)
