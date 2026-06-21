"""Branded Components V2 helpers shared by every cog.

Discord Components V2 messages are built from a `discord.ui.LayoutView`
containing a `Container` (the bordered/colored card) holding `TextDisplay`
and `Separator` items. These helpers keep that boilerplate and the RE
color palette in one place so every embed-like message looks consistent.
"""

from __future__ import annotations

import discord

import config

COLOR_BRAND = config.BRAND_COLOR
COLOR_SUCCESS = 0x57F287
COLOR_ERROR = 0xED4245
COLOR_WARNING = 0xFEE75C
COLOR_INFO = 0x5865F2


class InfoView(discord.ui.LayoutView):
    """A simple one-container layout: title, body text, optional footer."""

    def __init__(
        self,
        *,
        title: str,
        description: str = "",
        color: int = COLOR_BRAND,
        fields: list[tuple[str, str]] | None = None,
        footer: str | None = None,
        thumbnail_url: str | None = None,
    ) -> None:
        super().__init__(timeout=None)

        children: list[discord.ui.Item] = [discord.ui.TextDisplay(f"### {title}")]
        if description:
            children.append(discord.ui.TextDisplay(description))

        if fields:
            children.append(discord.ui.Separator())
            for name, value in fields:
                children.append(discord.ui.TextDisplay(f"**{name}**\n{value}"))

        if footer:
            children.append(discord.ui.Separator(spacing=discord.SeparatorSpacing.small))
            children.append(discord.ui.TextDisplay(f"-# {footer}"))

        container = discord.ui.Container(*children, accent_color=color)
        self.add_item(container)


def info(title: str, description: str = "", **kwargs) -> InfoView:
    return InfoView(title=title, description=description, color=COLOR_INFO, **kwargs)


def success(title: str, description: str = "", **kwargs) -> InfoView:
    return InfoView(title=f"✅ {title}", description=description, color=COLOR_SUCCESS, **kwargs)


def error(title: str, description: str = "", **kwargs) -> InfoView:
    return InfoView(title=f"⛔ {title}", description=description, color=COLOR_ERROR, **kwargs)


def warning(title: str, description: str = "", **kwargs) -> InfoView:
    return InfoView(title=f"⚠️ {title}", description=description, color=COLOR_WARNING, **kwargs)


def log_entry(title: str, fields: list[tuple[str, str]], color: int = COLOR_WARNING) -> InfoView:
    return InfoView(title=title, color=color, fields=fields)
