import asyncio

import discord
from discord import app_commands
from discord.ext import commands

import core.staff as staff
import core.tickets as tk
from utils.components import error, success
from utils.permissions import NotStaff, staff_or_manage_guild

DEFAULT_COLOR = 0x5865F2
DEFAULT_WELCOME_MESSAGE = "A member of staff will be with you shortly. Click below to close this ticket."


async def _toggle_claim(ticket: dict, user: discord.abc.User) -> tuple[str, int | None]:
    """Toggle claim state for a ticket. Returns (result, claimed_by) where result is
    'claimed', 'unclaimed', 'blocked' (already claimed by someone else), or 'not_staff'."""
    if not isinstance(user, discord.Member) or not await staff.is_staff(user):
        return "not_staff", ticket["claimed_by"]
    if ticket["claimed_by"] == user.id:
        await tk.set_claim(ticket["id"], None)
        return "unclaimed", None
    if ticket["claimed_by"] is not None:
        return "blocked", ticket["claimed_by"]
    await tk.set_claim(ticket["id"], user.id)
    return "claimed", user.id


async def _begin_close(channel: discord.abc.GuildChannel, ticket_id: int, closed_by: discord.abc.User, delay: int = 5) -> None:
    await tk.close_ticket(ticket_id, closed_by.id)
    await asyncio.sleep(delay)
    try:
        await channel.delete(reason=f"Ticket #{ticket_id} closed by {closed_by}")
    except discord.HTTPException:
        pass


def _parse_color(value: str | None) -> int:
    if not value:
        return DEFAULT_COLOR
    value = value.strip().lstrip("#")
    try:
        return int(value, 16)
    except ValueError:
        return DEFAULT_COLOR


class OpenTicketButton(discord.ui.Button):
    def __init__(self, panel: dict) -> None:
        super().__init__(
            style=discord.ButtonStyle.primary,
            label=panel["button_label"],
            custom_id=f"ticket_open:{panel['id']}",
            emoji="🎫",
        )
        self.panel = panel

    async def callback(self, interaction: discord.Interaction) -> None:
        panel = self.panel
        existing = await tk.get_open_ticket_for_user(interaction.guild_id, panel["id"], interaction.user.id)
        if existing is not None:
            await interaction.response.send_message(
                view=error("Ticket already open", f"You already have an open ticket: <#{existing['channel_id']}>"),
                ephemeral=True,
            )
            return

        guild = interaction.guild
        category = guild.get_channel(panel["category_id"]) if panel["category_id"] else None
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
        }
        if panel["support_role_id"]:
            role = guild.get_role(panel["support_role_id"])
            if role is not None:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        channel = await guild.create_text_channel(
            name=f"ticket-{interaction.user.name}"[:90],
            category=category,
            overwrites=overwrites,
            reason=f"Ticket opened by {interaction.user} via panel #{panel['id']}",
        )
        ticket_id = await tk.create_ticket(guild.id, panel["id"], channel.id, interaction.user.id)

        message = await channel.send(
            view=TicketChannelView(
                ticket_id,
                opener_id=interaction.user.id,
                support_role_id=panel["support_role_id"],
                welcome_message=panel["welcome_message"],
            ),
            allowed_mentions=discord.AllowedMentions(users=True, roles=True),
        )
        await tk.set_ticket_message(ticket_id, message.id)
        await interaction.response.send_message(view=success("Ticket created", f"Your ticket: {channel.mention}"), ephemeral=True)


class CloseTicketButton(discord.ui.Button):
    def __init__(self, ticket_id: int) -> None:
        super().__init__(style=discord.ButtonStyle.danger, label="Close Ticket", custom_id=f"ticket_close:{ticket_id}", emoji="🔒")
        self.ticket_id = ticket_id

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_message(
            view=success("Ticket closing", "This channel will be deleted in 5 seconds."),
        )
        await _begin_close(interaction.channel, self.ticket_id, interaction.user)


class ClaimTicketButton(discord.ui.Button):
    def __init__(self, ticket_id: int, claimed_by: int | None = None) -> None:
        claimed = claimed_by is not None
        super().__init__(
            style=discord.ButtonStyle.success if claimed else discord.ButtonStyle.secondary,
            label="Unclaim" if claimed else "Claim",
            custom_id=f"ticket_claim:{ticket_id}",
            emoji="🙋",
        )
        self.ticket_id = ticket_id

    async def callback(self, interaction: discord.Interaction) -> None:
        ticket = await tk.get_ticket(self.ticket_id)
        if ticket is None:
            await interaction.response.send_message(view=error("Not found", "This ticket no longer exists."), ephemeral=True)
            return

        result, claimed_by = await _toggle_claim(ticket, interaction.user)
        if result == "not_staff":
            await interaction.response.send_message(view=error("Missing permissions", "You need **Manage Server** or a staff role to claim tickets."), ephemeral=True)
            return
        if result == "blocked":
            await interaction.response.send_message(view=error("Already claimed", f"This ticket is already claimed by <@{claimed_by}>."), ephemeral=True)
            return

        panel = await tk.get_panel(ticket["panel_id"])
        support_role_id = panel["support_role_id"] if panel else None
        welcome_message = panel["welcome_message"] if panel else None
        view = TicketChannelView(self.ticket_id, opener_id=ticket["opener_id"], support_role_id=support_role_id, claimed_by=claimed_by, welcome_message=welcome_message)
        await interaction.response.edit_message(view=view)
        followup_view = success("Ticket claimed", "You've claimed this ticket.") if result == "claimed" else success("Ticket unclaimed", "You've unclaimed this ticket.")
        await interaction.followup.send(view=followup_view, ephemeral=True)


class TicketPanelView(discord.ui.LayoutView):
    def __init__(self, panel: dict) -> None:
        super().__init__(timeout=None)
        container = discord.ui.Container(
            discord.ui.TextDisplay(f"### {panel['title']}"),
            discord.ui.TextDisplay(panel["description"]),
            discord.ui.ActionRow(OpenTicketButton(panel)),
            accent_color=panel["color"],
        )
        self.add_item(container)


class TicketChannelView(discord.ui.LayoutView):
    def __init__(
        self,
        ticket_id: int,
        opener_id: int | None = None,
        support_role_id: int | None = None,
        claimed_by: int | None = None,
        welcome_message: str | None = None,
    ) -> None:
        super().__init__(timeout=None)
        mentions = " ".join(part for part in (f"<@{opener_id}>" if opener_id else "", f"<@&{support_role_id}>" if support_role_id else "") if part)
        children = []
        if mentions:
            children.append(discord.ui.TextDisplay(mentions))
        children.append(discord.ui.TextDisplay("### 🎫 Ticket open"))
        children.append(discord.ui.TextDisplay(welcome_message or DEFAULT_WELCOME_MESSAGE))
        children.append(discord.ui.TextDisplay(f"**Claimed by:** <@{claimed_by}>" if claimed_by else "**Status:** Unclaimed"))
        children.append(discord.ui.ActionRow(ClaimTicketButton(ticket_id, claimed_by), CloseTicketButton(ticket_id)))
        container = discord.ui.Container(*children, accent_color=DEFAULT_COLOR)
        self.add_item(container)


class PanelBuilderModal(discord.ui.Modal, title="Ticket Panel Builder"):
    panel_title = discord.ui.TextInput(label="Title", placeholder="Need help?", max_length=256)
    description = discord.ui.TextInput(
        label="Description", style=discord.TextStyle.paragraph, placeholder="Click the button below to open a ticket.", max_length=1000
    )
    color = discord.ui.TextInput(label="Accent color (hex, optional)", placeholder="5865F2", required=False, max_length=7)
    button_label = discord.ui.TextInput(label="Button label", default="Open Ticket", max_length=80)
    welcome_message = discord.ui.TextInput(
        label="Welcome message in new tickets (optional)",
        style=discord.TextStyle.paragraph,
        placeholder=DEFAULT_WELCOME_MESSAGE,
        required=False,
        max_length=1000,
    )

    def __init__(self, channel: discord.TextChannel, category: discord.CategoryChannel | None, support_role: discord.Role | None) -> None:
        super().__init__()
        self.channel = channel
        self.category = category
        self.support_role = support_role

    async def on_submit(self, interaction: discord.Interaction) -> None:
        color = _parse_color(self.color.value)
        panel_id = await tk.create_panel(
            guild_id=interaction.guild_id,
            channel_id=self.channel.id,
            title=self.panel_title.value,
            description=self.description.value,
            color=color,
            button_label=self.button_label.value or "Open Ticket",
            category_id=self.category.id if self.category else None,
            support_role_id=self.support_role.id if self.support_role else None,
            created_by=interaction.user.id,
            welcome_message=self.welcome_message.value or None,
        )
        panel = await tk.get_panel(panel_id)
        view = TicketPanelView(panel)
        message = await self.channel.send(view=view)
        await tk.set_panel_message(panel_id, message.id)
        await interaction.response.send_message(
            view=success("Ticket panel created", f"Panel #{panel_id} posted in {self.channel.mention}."), ephemeral=True
        )


async def _refresh_panel_message(bot: commands.Bot, panel: dict) -> None:
    if not panel["message_id"]:
        return
    channel = bot.get_channel(panel["channel_id"])
    if channel is None:
        return
    try:
        message = await channel.fetch_message(panel["message_id"])
        await message.edit(view=TicketPanelView(panel))
    except discord.HTTPException:
        pass


def _panel_summary_text(panel: dict) -> str:
    category_text = f"<#{panel['category_id']}>" if panel["category_id"] else "None"
    support_role_text = f"<@&{panel['support_role_id']}>" if panel["support_role_id"] else "None"
    lines = [
        f"### ⚙️ Configuring: {panel['title']}",
        f"**Description:** {panel['description']}",
        f"**Button label:** {panel['button_label']}",
        f"**Accent color:** #{panel['color']:06X}",
        f"**Category:** {category_text}",
        f"**Support role:** {support_role_text}",
        f"**Channel:** <#{panel['channel_id']}>",
        f"**Welcome message:** {panel['welcome_message'] or DEFAULT_WELCOME_MESSAGE}",
    ]
    return "\n".join(lines)


class EditTextModal(discord.ui.Modal, title="Edit Panel Text"):
    def __init__(self, panel: dict) -> None:
        super().__init__()
        self.panel_id = panel["id"]
        self.panel_title = discord.ui.TextInput(label="Title", default=panel["title"], max_length=256)
        self.description = discord.ui.TextInput(
            label="Description", style=discord.TextStyle.paragraph, default=panel["description"], max_length=1000
        )
        self.add_item(self.panel_title)
        self.add_item(self.description)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        await tk.update_panel(self.panel_id, title=self.panel_title.value, description=self.description.value)
        panel = await tk.get_panel(self.panel_id)
        await _refresh_panel_message(interaction.client, panel)
        await interaction.response.edit_message(view=PanelConfigView(panel))


class EditColorModal(discord.ui.Modal, title="Edit Accent Color"):
    color = discord.ui.TextInput(label="Accent color (hex)", placeholder="5865F2", max_length=7)

    def __init__(self, panel: dict) -> None:
        super().__init__()
        self.panel_id = panel["id"]
        self.color.default = f"{panel['color']:06X}"

    async def on_submit(self, interaction: discord.Interaction) -> None:
        await tk.update_panel(self.panel_id, color=_parse_color(self.color.value))
        panel = await tk.get_panel(self.panel_id)
        await _refresh_panel_message(interaction.client, panel)
        await interaction.response.edit_message(view=PanelConfigView(panel))


class EditLabelModal(discord.ui.Modal, title="Edit Button Label"):
    label_input = discord.ui.TextInput(label="Button label", max_length=80)

    def __init__(self, panel: dict) -> None:
        super().__init__()
        self.panel_id = panel["id"]
        self.label_input.default = panel["button_label"]

    async def on_submit(self, interaction: discord.Interaction) -> None:
        await tk.update_panel(self.panel_id, button_label=self.label_input.value or "Open Ticket")
        panel = await tk.get_panel(self.panel_id)
        await _refresh_panel_message(interaction.client, panel)
        await interaction.response.edit_message(view=PanelConfigView(panel))


class EditWelcomeModal(discord.ui.Modal, title="Edit Welcome Message"):
    welcome_message = discord.ui.TextInput(
        label="Welcome message in new tickets",
        style=discord.TextStyle.paragraph,
        placeholder=DEFAULT_WELCOME_MESSAGE,
        required=False,
        max_length=1000,
    )

    def __init__(self, panel: dict) -> None:
        super().__init__()
        self.panel_id = panel["id"]
        self.welcome_message.default = panel["welcome_message"]

    async def on_submit(self, interaction: discord.Interaction) -> None:
        await tk.update_panel(self.panel_id, welcome_message=self.welcome_message.value or None)
        panel = await tk.get_panel(self.panel_id)
        await _refresh_panel_message(interaction.client, panel)
        await interaction.response.edit_message(view=PanelConfigView(panel))


class EditTextButton(discord.ui.Button):
    def __init__(self, panel: dict) -> None:
        super().__init__(style=discord.ButtonStyle.secondary, label="Edit Text", emoji="📝")
        self.panel = panel

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_modal(EditTextModal(self.panel))


class EditColorButton(discord.ui.Button):
    def __init__(self, panel: dict) -> None:
        super().__init__(style=discord.ButtonStyle.secondary, label="Edit Color", emoji="🎨")
        self.panel = panel

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_modal(EditColorModal(self.panel))


class EditLabelButton(discord.ui.Button):
    def __init__(self, panel: dict) -> None:
        super().__init__(style=discord.ButtonStyle.secondary, label="Edit Button Label", emoji="🔤")
        self.panel = panel

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_modal(EditLabelModal(self.panel))


class EditWelcomeButton(discord.ui.Button):
    def __init__(self, panel: dict) -> None:
        super().__init__(style=discord.ButtonStyle.secondary, label="Edit Welcome Message", emoji="👋")
        self.panel = panel

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_modal(EditWelcomeModal(self.panel))


class DeleteButton(discord.ui.Button):
    def __init__(self, panel: dict) -> None:
        super().__init__(style=discord.ButtonStyle.danger, label="Delete Panel", emoji="🗑️")
        self.panel = panel

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.edit_message(view=DeleteConfirmView(self.panel))


class ConfirmDeleteButton(discord.ui.Button):
    def __init__(self, panel: dict) -> None:
        super().__init__(style=discord.ButtonStyle.danger, label="Confirm Delete", emoji="⚠️")
        self.panel = panel

    async def callback(self, interaction: discord.Interaction) -> None:
        channel = interaction.client.get_channel(self.panel["channel_id"])
        if channel is not None and self.panel["message_id"]:
            try:
                message = await channel.fetch_message(self.panel["message_id"])
                await message.delete()
            except discord.HTTPException:
                pass
        await tk.delete_panel(self.panel["id"])
        await interaction.response.edit_message(view=success("Panel deleted", f"**{self.panel['title']}** has been deleted."))


class CancelDeleteButton(discord.ui.Button):
    def __init__(self, panel: dict) -> None:
        super().__init__(style=discord.ButtonStyle.secondary, label="Cancel")
        self.panel = panel

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.edit_message(view=PanelConfigView(self.panel))


class DeleteConfirmView(discord.ui.LayoutView):
    def __init__(self, panel: dict) -> None:
        super().__init__()
        container = discord.ui.Container(
            discord.ui.TextDisplay(f"### ⚠️ Delete **{panel['title']}**?"),
            discord.ui.TextDisplay("This will remove the live panel message and all of its config. This cannot be undone."),
            discord.ui.ActionRow(ConfirmDeleteButton(panel), CancelDeleteButton(panel)),
            accent_color=0xED4245,
        )
        self.add_item(container)


class CategorySelect(discord.ui.ChannelSelect):
    def __init__(self, panel: dict) -> None:
        super().__init__(
            placeholder="Set ticket category (select none to clear)",
            channel_types=[discord.ChannelType.category],
            min_values=0,
            max_values=1,
        )
        self.panel = panel

    async def callback(self, interaction: discord.Interaction) -> None:
        category_id = self.values[0].id if self.values else None
        await tk.update_panel(self.panel["id"], category_id=category_id)
        panel = await tk.get_panel(self.panel["id"])
        await interaction.response.edit_message(view=PanelConfigView(panel))


class SupportRoleSelect(discord.ui.RoleSelect):
    def __init__(self, panel: dict) -> None:
        super().__init__(placeholder="Set support role (select none to clear)", min_values=0, max_values=1)
        self.panel = panel

    async def callback(self, interaction: discord.Interaction) -> None:
        role_id = self.values[0].id if self.values else None
        await tk.update_panel(self.panel["id"], support_role_id=role_id)
        panel = await tk.get_panel(self.panel["id"])
        await interaction.response.edit_message(view=PanelConfigView(panel))


class PanelConfigView(discord.ui.LayoutView):
    def __init__(self, panel: dict) -> None:
        super().__init__()
        container = discord.ui.Container(
            discord.ui.TextDisplay(_panel_summary_text(panel)),
            discord.ui.Separator(spacing=discord.SeparatorSpacing.small),
            discord.ui.ActionRow(EditTextButton(panel), EditColorButton(panel), EditLabelButton(panel), EditWelcomeButton(panel), DeleteButton(panel)),
            discord.ui.ActionRow(CategorySelect(panel)),
            discord.ui.ActionRow(SupportRoleSelect(panel)),
            accent_color=panel["color"],
        )
        self.add_item(container)


class PanelPickerSelect(discord.ui.Select):
    def __init__(self, panels: list[dict]) -> None:
        options = [
            discord.SelectOption(label=panel["title"][:100], value=str(panel["id"]), description=f"#{panel['id']} • <#{panel['channel_id']}>"[:100])
            for panel in panels[:25]
        ]
        super().__init__(placeholder="Choose a panel to configure", options=options)
        self.panels = {panel["id"]: panel for panel in panels}

    async def callback(self, interaction: discord.Interaction) -> None:
        panel = await tk.get_panel(int(self.values[0]))
        await interaction.response.edit_message(view=PanelConfigView(panel))


class PanelPickerView(discord.ui.LayoutView):
    def __init__(self, panels: list[dict]) -> None:
        super().__init__()
        container = discord.ui.Container(
            discord.ui.TextDisplay("### 🎫 Ticket Panel Config"),
            discord.ui.TextDisplay("Choose a panel below to edit its settings."),
            discord.ui.ActionRow(PanelPickerSelect(panels)),
            accent_color=DEFAULT_COLOR,
        )
        self.add_item(container)


class Tickets(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def cog_load(self) -> None:
        for panel in await tk.all_panels():
            self.bot.add_view(TicketPanelView(panel))
        for ticket in await tk.list_open_tickets():
            panel = await tk.get_panel(ticket["panel_id"])
            support_role_id = panel["support_role_id"] if panel else None
            welcome_message = panel["welcome_message"] if panel else None
            self.bot.add_view(
                TicketChannelView(
                    ticket["id"],
                    opener_id=ticket["opener_id"],
                    support_role_id=support_role_id,
                    claimed_by=ticket["claimed_by"],
                    welcome_message=welcome_message,
                )
            )

    ticketpanel_group = app_commands.Group(name="ticketpanel", description="Build and manage ticket panels")

    @ticketpanel_group.command(name="create", description="Open the ticket panel builder")
    @app_commands.describe(channel="Channel to post the panel in", category="Category new ticket channels are created under", support_role="Role pinged/given access on new tickets")
    @staff_or_manage_guild()
    async def create(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        category: discord.CategoryChannel | None = None,
        support_role: discord.Role | None = None,
    ) -> None:
        await interaction.response.send_modal(PanelBuilderModal(channel, category, support_role))

    ticket_group = app_commands.Group(name="ticket", description="Manage ticket panels")

    @ticket_group.command(name="claim", description="Claim or unclaim the ticket in this channel")
    @staff_or_manage_guild()
    async def claim(self, interaction: discord.Interaction) -> None:
        ticket = await tk.get_ticket_by_channel(interaction.channel_id)
        if ticket is None or ticket["status"] != "open":
            await interaction.response.send_message(view=error("Not a ticket", "This command can only be used inside an open ticket channel."), ephemeral=True)
            return

        result, claimed_by = await _toggle_claim(ticket, interaction.user)
        if result == "blocked":
            await interaction.response.send_message(view=error("Already claimed", f"This ticket is already claimed by <@{claimed_by}>."), ephemeral=True)
            return

        panel = await tk.get_panel(ticket["panel_id"])
        support_role_id = panel["support_role_id"] if panel else None
        welcome_message = panel["welcome_message"] if panel else None
        view = TicketChannelView(ticket["id"], opener_id=ticket["opener_id"], support_role_id=support_role_id, claimed_by=claimed_by, welcome_message=welcome_message)
        if ticket["message_id"]:
            try:
                message = await interaction.channel.fetch_message(ticket["message_id"])
                await message.edit(view=view)
            except discord.HTTPException:
                pass

        if result == "claimed":
            await interaction.response.send_message(view=success("Ticket claimed", "You've claimed this ticket."), ephemeral=True)
        else:
            await interaction.response.send_message(view=success("Ticket unclaimed", "You've unclaimed this ticket."), ephemeral=True)

    @ticket_group.command(name="close", description="Close the ticket in this channel (deletes it after a short delay)")
    @app_commands.describe(reason="Reason for closing this ticket (optional)")
    @staff_or_manage_guild()
    async def close(self, interaction: discord.Interaction, reason: str | None = None) -> None:
        ticket = await tk.get_ticket_by_channel(interaction.channel_id)
        if ticket is None:
            await interaction.response.send_message(view=error("Not a ticket", "This command can only be used inside a ticket channel."), ephemeral=True)
            return
        if ticket["status"] != "open":
            await interaction.response.send_message(view=error("Already closed", "This ticket is already closed."), ephemeral=True)
            return

        description = "This channel will be deleted in 5 seconds."
        if reason:
            description += f"\n**Reason:** {reason}"
        await interaction.response.send_message(view=success("Ticket closing", description))
        await _begin_close(interaction.channel, ticket["id"], interaction.user)

    @ticket_group.command(name="delete", description="Immediately delete the ticket channel in this channel (no delay)")
    @app_commands.describe(reason="Reason for deleting this ticket (optional)")
    @staff_or_manage_guild()
    async def delete(self, interaction: discord.Interaction, reason: str | None = None) -> None:
        ticket = await tk.get_ticket_by_channel(interaction.channel_id)
        if ticket is None:
            await interaction.response.send_message(view=error("Not a ticket", "This command can only be used inside a ticket channel."), ephemeral=True)
            return
        if ticket["status"] == "open":
            await tk.close_ticket(ticket["id"], interaction.user.id)

        await interaction.response.send_message(view=success("Ticket deleting", "This channel will be deleted now."))
        delete_reason = f"Ticket #{ticket['id']} deleted by {interaction.user}"
        if reason:
            delete_reason += f": {reason}"
        try:
            await interaction.channel.delete(reason=delete_reason)
        except discord.HTTPException as exc:
            await interaction.followup.send(view=error("Delete failed", str(exc)), ephemeral=True)

    @ticket_group.command(name="config", description="Configure an existing ticket panel via buttons and modals")
    @staff_or_manage_guild()
    async def config(self, interaction: discord.Interaction) -> None:
        panels = await tk.list_panels(interaction.guild_id)
        if not panels:
            await interaction.response.send_message(
                view=error("No panels", "Create one first with `/ticketpanel create`."), ephemeral=True
            )
            return
        await interaction.response.send_message(view=PanelPickerView(panels), ephemeral=True)

    async def cog_app_command_error(self, interaction: discord.Interaction, exc: app_commands.AppCommandError) -> None:
        if isinstance(exc, (app_commands.MissingPermissions, NotStaff)):
            await interaction.response.send_message(view=error("Missing permissions", str(exc) or "You need **Manage Server** or a staff role to do this."), ephemeral=True)
            return
        raise exc


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Tickets(bot))
