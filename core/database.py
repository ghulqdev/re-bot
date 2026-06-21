import logging

import asyncmy

import config

log = logging.getLogger("rebot.database")


class Database:
    """Thin wrapper around an asyncmy connection pool."""

    def __init__(self) -> None:
        self.pool: asyncmy.Pool | None = None

    async def connect(self) -> None:
        self.pool = await asyncmy.create_pool(
            host=config.DB_HOST,
            port=config.DB_PORT,
            user=config.DB_USER,
            password=config.DB_PASSWORD,
            db=config.DB_NAME,
            autocommit=True,
            minsize=1,
            maxsize=10,
        )
        log.info("Connected to MySQL at %s:%s/%s", config.DB_HOST, config.DB_PORT, config.DB_NAME)

    async def close(self) -> None:
        if self.pool is not None:
            self.pool.close()
            await self.pool.wait_closed()

    async def execute(self, query: str, *args) -> int:
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(query, args)
                return cur.lastrowid

    async def fetchone(self, query: str, *args) -> dict | None:
        async with self.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
                await cur.execute(query, args)
                return await cur.fetchone()

    async def fetchall(self, query: str, *args) -> list[dict]:
        async with self.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
                await cur.execute(query, args)
                return await cur.fetchall()


db = Database()
