import re

_UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
_PART_RE = re.compile(r"(\d+)\s*([smhdw])", re.IGNORECASE)


def parse_duration(text: str) -> int | None:
    """Parse strings like '1h30m', '2d', '45m' into seconds. None if unparseable."""
    text = text.strip().lower()
    matches = _PART_RE.findall(text)
    if not matches:
        return None
    total = 0
    for amount, unit in matches:
        total += int(amount) * _UNIT_SECONDS[unit]
    return total or None


def humanize(seconds: int) -> str:
    seconds = int(seconds)
    if seconds <= 0:
        return "0s"
    parts = []
    for unit, unit_seconds in (("d", 86400), ("h", 3600), ("m", 60), ("s", 1)):
        value, seconds = divmod(seconds, unit_seconds)
        if value:
            parts.append(f"{value}{unit}")
    return " ".join(parts) or "0s"
