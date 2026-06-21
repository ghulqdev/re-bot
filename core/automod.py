from __future__ import annotations

from core.database import db


async def get_settings(guild_id: int) -> dict:
    row = await db.fetchone("SELECT * FROM automod_settings WHERE guild_id = %s", guild_id)
    if row is None:
        await db.execute("INSERT INTO automod_settings (guild_id) VALUES (%s)", guild_id)
        row = {"guild_id": guild_id, "enabled": False, "use_default_list": True}
    return row


async def set_enabled(guild_id: int, enabled: bool) -> None:
    await get_settings(guild_id)
    await db.execute("UPDATE automod_settings SET enabled = %s WHERE guild_id = %s", enabled, guild_id)


async def set_use_default_list(guild_id: int, enabled: bool) -> None:
    await get_settings(guild_id)
    await db.execute("UPDATE automod_settings SET use_default_list = %s WHERE guild_id = %s", enabled, guild_id)


async def add_word(guild_id: int, word: str, added_by: int) -> bool:
    existing = await db.fetchone(
        "SELECT 1 FROM automod_words WHERE guild_id = %s AND word = %s", guild_id, word.lower()
    )
    if existing is not None:
        return False
    await db.execute(
        "INSERT INTO automod_words (guild_id, word, added_by) VALUES (%s, %s, %s)", guild_id, word.lower(), added_by
    )
    return True


async def remove_word(guild_id: int, word: str) -> bool:
    existing = await db.fetchone(
        "SELECT 1 FROM automod_words WHERE guild_id = %s AND word = %s", guild_id, word.lower()
    )
    if existing is None:
        return False
    await db.execute("DELETE FROM automod_words WHERE guild_id = %s AND word = %s", guild_id, word.lower())
    return True


async def list_words(guild_id: int) -> list[str]:
    rows = await db.fetchall("SELECT word FROM automod_words WHERE guild_id = %s ORDER BY word", guild_id)
    return [r["word"] for r in rows]
