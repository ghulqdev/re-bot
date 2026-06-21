from __future__ import annotations

from core.database import db


async def create_panel(
    guild_id: int,
    channel_id: int,
    title: str,
    description: str,
    color: int,
    button_label: str,
    category_id: int | None,
    support_role_id: int | None,
    created_by: int,
    welcome_message: str | None = None,
) -> int:
    return await db.execute(
        "INSERT INTO ticket_panels (guild_id, channel_id, title, description, color, button_label, "
        "category_id, support_role_id, created_by, welcome_message) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        guild_id,
        channel_id,
        title,
        description,
        color,
        button_label,
        category_id,
        support_role_id,
        created_by,
        welcome_message,
    )


async def set_panel_message(panel_id: int, message_id: int) -> None:
    await db.execute("UPDATE ticket_panels SET message_id = %s WHERE id = %s", message_id, panel_id)


async def get_panel(panel_id: int) -> dict | None:
    return await db.fetchone("SELECT * FROM ticket_panels WHERE id = %s", panel_id)


async def all_panels() -> list[dict]:
    return await db.fetchall("SELECT * FROM ticket_panels")


async def list_panels(guild_id: int) -> list[dict]:
    return await db.fetchall("SELECT * FROM ticket_panels WHERE guild_id = %s ORDER BY id", guild_id)


async def update_panel(panel_id: int, **fields) -> None:
    if not fields:
        return
    columns = ", ".join(f"{column} = %s" for column in fields)
    await db.execute(f"UPDATE ticket_panels SET {columns} WHERE id = %s", *fields.values(), panel_id)


async def delete_panel(panel_id: int) -> None:
    await db.execute("DELETE FROM tickets WHERE panel_id = %s", panel_id)
    await db.execute("DELETE FROM ticket_panels WHERE id = %s", panel_id)


async def get_open_ticket_for_user(guild_id: int, panel_id: int, opener_id: int) -> dict | None:
    return await db.fetchone(
        "SELECT * FROM tickets WHERE guild_id = %s AND panel_id = %s AND opener_id = %s AND status = 'open'",
        guild_id,
        panel_id,
        opener_id,
    )


async def create_ticket(guild_id: int, panel_id: int, channel_id: int, opener_id: int) -> int:
    return await db.execute(
        "INSERT INTO tickets (guild_id, panel_id, channel_id, opener_id) VALUES (%s, %s, %s, %s)",
        guild_id,
        panel_id,
        channel_id,
        opener_id,
    )


async def list_open_tickets() -> list[dict]:
    return await db.fetchall("SELECT * FROM tickets WHERE status = 'open'")


async def get_ticket(ticket_id: int) -> dict | None:
    return await db.fetchone("SELECT * FROM tickets WHERE id = %s", ticket_id)


async def get_ticket_by_channel(channel_id: int) -> dict | None:
    return await db.fetchone("SELECT * FROM tickets WHERE channel_id = %s", channel_id)


async def set_ticket_message(ticket_id: int, message_id: int) -> None:
    await db.execute("UPDATE tickets SET message_id = %s WHERE id = %s", message_id, ticket_id)


async def set_claim(ticket_id: int, claimed_by: int | None) -> None:
    await db.execute("UPDATE tickets SET claimed_by = %s WHERE id = %s", claimed_by, ticket_id)


async def close_ticket(ticket_id: int, closed_by: int) -> None:
    await db.execute(
        "UPDATE tickets SET status = 'closed', closed_at = UTC_TIMESTAMP(), closed_by = %s WHERE id = %s",
        closed_by,
        ticket_id,
    )
