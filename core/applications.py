from __future__ import annotations

import json

from core.database import db


async def create_application(
    guild_id: int,
    name: str,
    review_channel_id: int,
    questions: list[str],
    grant_role_id: int | None,
    created_by: int,
) -> int:
    app_id = await db.execute(
        "INSERT INTO applications (guild_id, name, review_channel_id, grant_role_id, created_by) "
        "VALUES (%s, %s, %s, %s, %s)",
        guild_id,
        name,
        review_channel_id,
        grant_role_id,
        created_by,
    )
    for position, question in enumerate(questions):
        await db.execute(
            "INSERT INTO application_questions (application_id, position, question) VALUES (%s, %s, %s)",
            app_id,
            position,
            question,
        )
    return app_id


async def get_application(guild_id: int, name: str) -> dict | None:
    return await db.fetchone(
        "SELECT * FROM applications WHERE guild_id = %s AND name = %s", guild_id, name
    )


async def get_application_by_id(application_id: int) -> dict | None:
    return await db.fetchone("SELECT * FROM applications WHERE id = %s", application_id)


async def list_applications(guild_id: int) -> list[dict]:
    return await db.fetchall("SELECT * FROM applications WHERE guild_id = %s ORDER BY name", guild_id)


async def get_questions(application_id: int) -> list[str]:
    rows = await db.fetchall(
        "SELECT question FROM application_questions WHERE application_id = %s ORDER BY position", application_id
    )
    return [r["question"] for r in rows]


async def set_enabled(application_id: int, enabled: bool) -> None:
    await db.execute("UPDATE applications SET enabled = %s WHERE id = %s", enabled, application_id)


async def list_with_panels() -> list[dict]:
    return await db.fetchall("SELECT * FROM applications WHERE panel_message_id IS NOT NULL")


async def set_panel_message(application_id: int, channel_id: int, message_id: int) -> None:
    await db.execute(
        "UPDATE applications SET panel_channel_id = %s, panel_message_id = %s WHERE id = %s",
        channel_id,
        message_id,
        application_id,
    )


async def delete_application(application_id: int) -> None:
    await db.execute("DELETE FROM application_questions WHERE application_id = %s", application_id)
    await db.execute("DELETE FROM applications WHERE id = %s", application_id)


async def has_pending_submission(application_id: int, user_id: int) -> bool:
    row = await db.fetchone(
        "SELECT 1 FROM application_submissions WHERE application_id = %s AND user_id = %s AND status = 'pending'",
        application_id,
        user_id,
    )
    return row is not None


async def create_submission(application_id: int, guild_id: int, user_id: int, answers: list[str]) -> int:
    return await db.execute(
        "INSERT INTO application_submissions (application_id, guild_id, user_id, answers) VALUES (%s, %s, %s, %s)",
        application_id,
        guild_id,
        user_id,
        json.dumps(answers),
    )


async def set_submission_message(submission_id: int, channel_id: int, message_id: int) -> None:
    await db.execute(
        "UPDATE application_submissions SET channel_id = %s, message_id = %s WHERE id = %s",
        channel_id,
        message_id,
        submission_id,
    )


async def get_submission(submission_id: int) -> dict | None:
    row = await db.fetchone("SELECT * FROM application_submissions WHERE id = %s", submission_id)
    if row is not None and isinstance(row["answers"], str):
        row["answers"] = json.loads(row["answers"])
    return row


async def set_submission_status(submission_id: int, status: str, reviewed_by: int) -> None:
    await db.execute(
        "UPDATE application_submissions SET status = %s, reviewed_by = %s, reviewed_at = UTC_TIMESTAMP() WHERE id = %s",
        status,
        reviewed_by,
        submission_id,
    )


async def pending_submissions() -> list[dict]:
    rows = await db.fetchall("SELECT * FROM application_submissions WHERE status = 'pending'")
    for row in rows:
        if isinstance(row["answers"], str):
            row["answers"] = json.loads(row["answers"])
    return rows
