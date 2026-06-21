"""Per-guild settings row helpers (toggles, log channel)."""

from __future__ import annotations

from core.database import db

_DEFAULTS = {
    "blacklist_user_enabled": True,
    "blacklist_server_enabled": True,
    "log_channel_id": None,
    "bot_nickname": None,
}


async def get_settings(guild_id: int) -> dict:
    row = await db.fetchone("SELECT * FROM guild_settings WHERE guild_id = %s", guild_id)
    if row is None:
        await db.execute("INSERT INTO guild_settings (guild_id) VALUES (%s)", guild_id)
        row = {"guild_id": guild_id, **_DEFAULTS}
    return row


async def set_log_channel(guild_id: int, channel_id: int | None) -> None:
    await get_settings(guild_id)
    await db.execute(
        "UPDATE guild_settings SET log_channel_id = %s WHERE guild_id = %s",
        channel_id,
        guild_id,
    )


async def set_toggle(guild_id: int, key: str, value: bool) -> None:
    if key not in ("blacklist_user_enabled", "blacklist_server_enabled"):
        raise ValueError(f"Unknown toggle key: {key}")
    await get_settings(guild_id)
    await db.execute(f"UPDATE guild_settings SET {key} = %s WHERE guild_id = %s", value, guild_id)
