import os

from dotenv import load_dotenv

load_dotenv()


def _int_env(name: str, default: int | None = None) -> int | None:
    value = os.getenv(name)
    if value in (None, ""):
        return default
    return int(value, 0)


DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "")
RE_GUILD_ID = _int_env("RE_GUILD_ID")
PREMIUM_ROLE = _int_env("PREMIUM_ROLE")

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = _int_env("DB_PORT", 3306)
DB_USER = os.getenv("DB_USER", "rebot")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "rebot")

BRAND_COLOR = _int_env("BRAND_COLOR", 0x5865F2)
