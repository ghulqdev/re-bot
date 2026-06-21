import datetime
import random

import discord
from discord import app_commands
from discord.ext import commands, tasks

import core.giveaways as gw
from utils.components import error, success
from utils.duration import humanize, parse_duration
from utils.permissions import NotStaff, staff_or_manage_guild

GIVEAWAY_COLOR = 0xF47FFF


def _ends_timestamp(ends_at: datetime.datetime) -> int:
    if ends_at.tzinfo is None:
        ends_at = ends_at.replace(tzinfo=datetime.timezone.utc)
    return int(ends_at.timestamp())


def _parse_color(value: str | None) -> int | None:
    if not value:
        return None
    value = value.strip().lstrip("#")
    try:
        return int(value, 16)
    except ValueError:
        return None


def weighted_draw(weighted_pool: list[int], k: int) -> list[int]:
    """Pick up to k unique winners from a pool where user_id may repeat (= entry weight)."""
    pool = list(weighted_pool)
    chosen: list[int] = []
    while pool and len(chosen) < k:
        pick = random.choice(pool)
        chosen.append(pick)
        pool = [p for p in pool if p != pick]
    return chosen


async def _build_weighted_pool(guild: discord.Guild | None, giveaway_id: int, entrants: list[int]) -> list[int]:
    bonus_roles = await gw.get_bonus_roles(giveaway_id)
    if not bonus_roles or guild is None:
        return list(entrants)
    bonus_by_role = {b["role_id"]: b["bonus_entries"] for b in bonus_roles}
    pool: list[int] = []
    for user_id in entrants:
        member = guild.get_member(user_id)
        weight = 1
        if member is not None:
            weight += sum(bonus_by_role.get(role.id, 0) for role in member.roles)
        pool.extend([user_id] * weight)
    return pool


class EnterGiveawayButton(discord.ui.Button):
    def __init__(self, giveaway_id: int, entry_count: int, ended: bool = False) -> None:
        super().__init__(
            style=discord.ButtonStyle.success if not ended else discord.ButtonStyle.secondary,
            label=f"🎉 Enter ({entry_count})" if not ended else "Giveaway ended",
            custom_id=f"giveaway_enter:{giveaway_id}",
            disabled=ended,
        )
        self.giveaway_id = giveaway_id

    async def callback(self, interaction: discord.Interaction) -> None:
        giveaway = await gw.get(self.giveaway_id)
        if giveaway is None or giveaway["ended"]:
            await interaction.response.send_message(view=error("Giveaway ended", "This giveaway is no longer accepting entries."), ephemeral=True)
            return

        if giveaway["required_role_id"]:
            member = interaction.user
            if not isinstance(member, discord.Member) or giveaway["required_role_id"] not in (r.id for r in member.roles):
                await interaction.response.send_message(view=error("Missing role", f"You need <@&{giveaway['required_role_id']}> to enter this giveaway."), ephemeral=True)
                return

        added = await gw.add_entry(self.giveaway_id, interaction.user.id)
        if not added:
            await interaction.response.send_message(view=error("Already entered", "You're already in this giveaway. Good luck!"), ephemeral=True)
            return

        count = await gw.entry_count(self.giveaway_id)
        bonus_roles = await gw.get_bonus_roles(self.giveaway_id)
        view = GiveawayView(giveaway, count, bonus_roles)
        await interaction.response.edit_message(view=view)
        await interaction.followup.send(view=success("Entered!", f"You're in for **{giveaway['prize']}**. Good luck!"), ephemeral=True)


class GiveawayView(discord.ui.LayoutView):
    def __init__(self, giveaway: dict, entry_count: int, bonus_roles: list[dict] | None = None, ended: bool = False) -> None:
        super().__init__(timeout=None)
        status_line = (
            f"Ends: <t:{_ends_timestamp(giveaway['ends_at'])}:R>"
            if not ended
            else "**Giveaway ended**"
        )
        lines = [
            f"**ID:** #{giveaway['id']}",
            f"**Prize:** {giveaway['prize']}",
            f"**Winners:** {giveaway['winner_count']}",
            f"**Hosted by:** <@{giveaway['host_id']}>",
            status_line,
        ]
        if giveaway["required_role_id"]:
            lines.append(f"**Requires role:** <@&{giveaway['required_role_id']}>")
        if bonus_roles:
            bonus_text = ", ".join(f"<@&{b['role_id']}> +{b['bonus_entries']}" for b in bonus_roles)
            lines.append(f"**Bonus entries:** {bonus_text}")
        lines.append(f"**Entries:** {entry_count}")

        title = discord.ui.TextDisplay("### 🎉 GIVEAWAY 🎉")
        body = discord.ui.TextDisplay("\n".join(lines))
        thumbnail_url = giveaway.get("thumbnail_url")
        if thumbnail_url:
            header = discord.ui.Section(title, body, accessory=discord.ui.Thumbnail(media=thumbnail_url))
            header_children = [header]
        else:
            header_children = [title, body]

        children: list[discord.ui.Item] = [*header_children]
        image_url = giveaway.get("image_url")
        if image_url:
            children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=image_url)))
        children.append(discord.ui.ActionRow(EnterGiveawayButton(giveaway["id"], entry_count, ended)))

        container = discord.ui.Container(*children, accent_color=giveaway.get("color") or GIVEAWAY_COLOR)
        self.add_item(container)


class Giveaways(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.check_due_giveaways.start()

    def cog_unload(self) -> None:
        self.check_due_giveaways.cancel()

    async def cog_load(self) -> None:
        for giveaway in await gw.active_giveaways():
            count = await gw.entry_count(giveaway["id"])
            bonus_roles = await gw.get_bonus_roles(giveaway["id"])
            self.bot.add_view(GiveawayView(giveaway, count, bonus_roles))

    @tasks.loop(seconds=30)
    async def check_due_giveaways(self) -> None:
        for giveaway in await gw.due_giveaways():
            await self._finish_giveaway(giveaway)

    @check_due_giveaways.before_loop
    async def _before(self) -> None:
        await self.bot.wait_until_ready()

    async def _finish_giveaway(self, giveaway: dict) -> None:
        await gw.mark_ended(giveaway["id"])
        entrants = await gw.entrant_ids(giveaway["id"])

        channel = self.bot.get_channel(giveaway["channel_id"])
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(giveaway["channel_id"])
            except discord.HTTPException:
                channel = None

        guild = channel.guild if isinstance(channel, discord.abc.GuildChannel) else None
        pool = await _build_weighted_pool(guild, giveaway["id"], entrants)
        winners = weighted_draw(pool, giveaway["winner_count"]) if pool else []

        if channel is not None and giveaway["message_id"]:
            try:
                message = await channel.fetch_message(giveaway["message_id"])
                bonus_roles = await gw.get_bonus_roles(giveaway["id"])
                await message.edit(view=GiveawayView(giveaway, len(entrants), bonus_roles, ended=True))
            except discord.HTTPException:
                pass

        if channel is None:
            return

        if not winners:
            await channel.send(view=error("Giveaway ended", f"No valid entries for **{giveaway['prize']}**. No winner could be drawn."))
            return

        mentions = ", ".join(f"<@{w}>" for w in winners)
        await channel.send(
            view=success("Giveaway ended", f"🎉 Congratulations {mentions}! You won **{giveaway['prize']}**."),
            allowed_mentions=discord.AllowedMentions(users=True),
        )

    giveaway_group = app_commands.Group(name="giveaway", description="Run giveaways on this server")
    template_group = app_commands.Group(name="template", description="Manage reusable giveaway templates", parent=giveaway_group)

    @giveaway_group.command(name="start", description="Start a giveaway")
    @app_commands.describe(
        prize="What's being given away",
        duration="e.g. 1h, 30m, 2d",
        winners="How many winners",
        required_role="Role required to enter (optional)",
        template="Load saved defaults from a template (optional)",
        image="Image file shown in the giveaway (optional)",
        thumbnail="Thumbnail file shown in the giveaway (optional)",
        color="Accent color hex, e.g. F47FFF (optional)",
        bonus_role1="Role that grants extra entries (optional)",
        bonus_entries1="Extra entries granted by bonus_role1",
        bonus_role2="Another bonus role (optional)",
        bonus_entries2="Extra entries granted by bonus_role2",
        bonus_role3="Another bonus role (optional)",
        bonus_entries3="Extra entries granted by bonus_role3",
    )
    @staff_or_manage_guild()
    async def start(
        self,
        interaction: discord.Interaction,
        prize: str | None = None,
        duration: str | None = None,
        winners: int | None = None,
        required_role: discord.Role | None = None,
        template: str | None = None,
        image: discord.Attachment | None = None,
        thumbnail: discord.Attachment | None = None,
        color: str | None = None,
        bonus_role1: discord.Role | None = None,
        bonus_entries1: int = 1,
        bonus_role2: discord.Role | None = None,
        bonus_entries2: int = 1,
        bonus_role3: discord.Role | None = None,
        bonus_entries3: int = 1,
    ) -> None:
        tpl = await gw.get_template(interaction.guild_id, template) if template else None
        if template and tpl is None:
            await interaction.response.send_message(view=error("Template not found", f"No template named **{template}**."), ephemeral=True)
            return

        prize = prize or (tpl["prize"] if tpl else None)
        winners = winners or (tpl["winner_count"] if tpl else 1)
        required_role = required_role or (interaction.guild.get_role(tpl["required_role_id"]) if tpl and tpl["required_role_id"] else None)
        image_url = image.url if image else (tpl["image_url"] if tpl else None)
        thumbnail_url = thumbnail.url if thumbnail else (tpl["thumbnail_url"] if tpl else None)
        resolved_color = _parse_color(color) if color else (tpl["color"] if tpl else None)

        if not prize:
            await interaction.response.send_message(view=error("Missing prize", "Specify a `prize`, or a `template` that has one saved."), ephemeral=True)
            return
        if not duration:
            await interaction.response.send_message(view=error("Missing duration", "Specify a `duration`, e.g. `30m`, `1h`, `2d`."), ephemeral=True)
            return

        seconds = parse_duration(duration)
        if seconds is None:
            await interaction.response.send_message(view=error("Invalid duration", "Use something like `30m`, `1h`, `2d`, or `1h30m`."), ephemeral=True)
            return
        if winners < 1:
            await interaction.response.send_message(view=error("Invalid winner count", "Winners must be at least 1."), ephemeral=True)
            return

        bonus_pairs = [
            (bonus_role1, bonus_entries1),
            (bonus_role2, bonus_entries2),
            (bonus_role3, bonus_entries3),
        ]

        ends_at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=seconds)
        giveaway_id = await gw.create(
            interaction.guild_id,
            interaction.channel_id,
            interaction.user.id,
            prize,
            winners,
            ends_at,
            required_role.id if required_role else None,
            resolved_color,
            image_url,
            thumbnail_url,
        )
        for role, bonus in bonus_pairs:
            if role is not None and bonus > 0:
                await gw.add_bonus_role(giveaway_id, role.id, bonus)

        giveaway = await gw.get(giveaway_id)
        bonus_roles = await gw.get_bonus_roles(giveaway_id)
        view = GiveawayView(giveaway, 0, bonus_roles)
        message = await interaction.channel.send(view=view)
        await gw.set_message(giveaway_id, message.id)
        await interaction.response.send_message(
            view=success("Giveaway started", f"#{giveaway_id} for **{prize}** ends in {humanize(seconds)}."), ephemeral=True
        )

    @start.autocomplete("template")
    async def _template_autocomplete(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        templates = await gw.list_templates(interaction.guild_id)
        return [app_commands.Choice(name=t["name"], value=t["name"]) for t in templates if current.lower() in t["name"].lower()][:25]

    @giveaway_group.command(name="end", description="End a giveaway early and draw winners now")
    @staff_or_manage_guild()
    async def end(self, interaction: discord.Interaction, giveaway_id: int) -> None:
        giveaway = await gw.get(giveaway_id)
        if giveaway is None or giveaway["guild_id"] != interaction.guild_id:
            await interaction.response.send_message(view=error("Not found", f"No giveaway #{giveaway_id} on this server."), ephemeral=True)
            return
        if giveaway["ended"]:
            await interaction.response.send_message(view=error("Already ended", f"Giveaway #{giveaway_id} already ended."), ephemeral=True)
            return
        await self._finish_giveaway(giveaway)
        await interaction.response.send_message(view=success("Giveaway ended", f"#{giveaway_id} ended and winners drawn."), ephemeral=True)

    @giveaway_group.command(name="reroll", description="Reroll a winner for an ended giveaway")
    @staff_or_manage_guild()
    async def reroll(self, interaction: discord.Interaction, giveaway_id: int) -> None:
        giveaway = await gw.get(giveaway_id)
        if giveaway is None or giveaway["guild_id"] != interaction.guild_id:
            await interaction.response.send_message(view=error("Not found", f"No giveaway #{giveaway_id} on this server."), ephemeral=True)
            return
        if not giveaway["ended"]:
            await interaction.response.send_message(view=error("Still running", f"Giveaway #{giveaway_id} hasn't ended yet."), ephemeral=True)
            return
        entrants = await gw.entrant_ids(giveaway_id)
        if not entrants:
            await interaction.response.send_message(view=error("No entries", "There are no entrants to reroll from."), ephemeral=True)
            return
        pool = await _build_weighted_pool(interaction.guild, giveaway_id, entrants)
        winner = random.choice(pool)
        await interaction.response.send_message(view=success("Rerolled", f"🎉 New winner for **{giveaway['prize']}**: <@{winner}>"))

    @giveaway_group.command(name="info", description="Show full details for a giveaway by its ID")
    async def info(self, interaction: discord.Interaction, giveaway_id: int) -> None:
        giveaway = await gw.get(giveaway_id)
        if giveaway is None or giveaway["guild_id"] != interaction.guild_id:
            await interaction.response.send_message(view=error("Not found", f"No giveaway #{giveaway_id} on this server."), ephemeral=True)
            return
        count = await gw.entry_count(giveaway_id)
        bonus_roles = await gw.get_bonus_roles(giveaway_id)
        await interaction.response.send_message(view=GiveawayView(giveaway, count, bonus_roles, ended=giveaway["ended"]), ephemeral=True)

    @app_commands.describe(
        name="Name to save this template under",
        prize="What's being given away",
        winners="How many winners",
        required_role="Role required to enter (optional)",
        image="Image file shown in the giveaway (optional)",
        thumbnail="Thumbnail file shown in the giveaway (optional)",
        color="Accent color hex, e.g. F47FFF (optional)",
    )
    @template_group.command(name="save", description="Save a reusable giveaway template")
    @staff_or_manage_guild()
    async def template_save(
        self,
        interaction: discord.Interaction,
        name: str,
        prize: str,
        winners: int = 1,
        required_role: discord.Role | None = None,
        image: discord.Attachment | None = None,
        thumbnail: discord.Attachment | None = None,
        color: str | None = None,
    ) -> None:
        await gw.save_template(
            interaction.guild_id,
            name,
            prize,
            winners,
            required_role.id if required_role else None,
            _parse_color(color),
            image.url if image else None,
            thumbnail.url if thumbnail else None,
            interaction.user.id,
        )
        await interaction.response.send_message(view=success("Template saved", f"**{name}** can now be used with `/giveaway start template:{name}`."), ephemeral=True)

    @template_group.command(name="list", description="List this server's giveaway templates")
    @staff_or_manage_guild()
    async def template_list(self, interaction: discord.Interaction) -> None:
        templates = await gw.list_templates(interaction.guild_id)
        if not templates:
            await interaction.response.send_message(view=success("No templates", "No giveaway templates have been saved yet."), ephemeral=True)
            return
        fields = [(t["name"], f"{t['prize']} • {t['winner_count']} winner(s)") for t in templates]
        await interaction.response.send_message(view=success("Giveaway templates", "", fields=fields), ephemeral=True)

    @template_group.command(name="delete", description="Delete a giveaway template")
    @staff_or_manage_guild()
    async def template_delete(self, interaction: discord.Interaction, name: str) -> None:
        deleted = await gw.delete_template(interaction.guild_id, name)
        view = success("Deleted", f"Template **{name}** removed.") if deleted else error("Not found", f"No template named **{name}**.")
        await interaction.response.send_message(view=view, ephemeral=True)

    @template_delete.autocomplete("name")
    async def _template_delete_autocomplete(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        templates = await gw.list_templates(interaction.guild_id)
        return [app_commands.Choice(name=t["name"], value=t["name"]) for t in templates if current.lower() in t["name"].lower()][:25]

    async def cog_app_command_error(self, interaction: discord.Interaction, exc: app_commands.AppCommandError) -> None:
        if isinstance(exc, (app_commands.MissingPermissions, NotStaff)):
            await interaction.response.send_message(view=error("Missing permissions", str(exc) or "You need **Manage Server** or a staff role to do this."), ephemeral=True)
            return
        raise exc


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Giveaways(bot))
