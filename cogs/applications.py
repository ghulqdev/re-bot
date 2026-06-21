import discord
from discord import app_commands
from discord.ext import commands

import core.applications as apps
import core.staff as staff_mod
from utils.components import InfoView, error, success
from utils.permissions import NotStaff, staff_or_manage_guild

APPLICATION_COLOR = 0x57F287
MAX_QUESTIONS = 5


class ApplicationModal(discord.ui.Modal):
    def __init__(self, application: dict, questions: list[str]) -> None:
        super().__init__(title=application["name"][:45])
        self.application = application
        self.inputs: list[discord.ui.TextInput] = []
        for question in questions:
            text_input = discord.ui.TextInput(label=question[:45], placeholder=question[:100], style=discord.TextStyle.paragraph, max_length=1000)
            self.inputs.append(text_input)
            self.add_item(text_input)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        answers = [str(i.value) for i in self.inputs]
        questions = await apps.get_questions(self.application["id"])
        submission_id = await apps.create_submission(self.application["id"], interaction.guild_id, interaction.user.id, answers)

        review_channel = interaction.guild.get_channel(self.application["review_channel_id"])
        if review_channel is None:
            await interaction.response.send_message(view=error("Submitted, but...", "The review channel for this application is missing. Contact an admin."), ephemeral=True)
            return

        view = ReviewView(submission_id, self.application["name"], interaction.user, list(zip(questions, answers)))
        message = await review_channel.send(view=view)
        await apps.set_submission_message(submission_id, review_channel.id, message.id)

        await interaction.response.send_message(
            view=success("Application submitted", f"Your application for **{self.application['name']}** has been sent for review."), ephemeral=True
        )


def _review_fields(applicant: discord.abc.User, qa_pairs: list[tuple[str, str]], status: str | None = None) -> list[tuple[str, str]]:
    fields = [("Applicant", f"{applicant} (`{applicant.id}`)")]
    for question, answer in qa_pairs:
        fields.append((question, answer[:1000] or "-"))
    if status:
        fields.append(("Status", status))
    return fields


class ReviewView(discord.ui.LayoutView):
    def __init__(self, submission_id: int, app_name: str, applicant: discord.abc.User, qa_pairs: list[tuple[str, str]], status: str | None = None) -> None:
        super().__init__(timeout=None)
        fields = _review_fields(applicant, qa_pairs, status)
        children = [discord.ui.TextDisplay(f"### 📋 {app_name} application")]
        for name, value in fields:
            children.append(discord.ui.TextDisplay(f"**{name}**\n{value}"))
        if status is None:
            children.append(discord.ui.ActionRow(AcceptButton(submission_id), DenyButton(submission_id)))
        container = discord.ui.Container(*children, accent_color=APPLICATION_COLOR if status is None else (0x57F287 if status == "Accepted" else 0xED4245))
        self.add_item(container)


class AcceptButton(discord.ui.Button):
    def __init__(self, submission_id: int) -> None:
        super().__init__(style=discord.ButtonStyle.success, label="Accept", custom_id=f"app_accept:{submission_id}", emoji="✅")
        self.submission_id = submission_id

    async def callback(self, interaction: discord.Interaction) -> None:
        await _resolve(interaction, self.submission_id, "accepted")


class DenyButton(discord.ui.Button):
    def __init__(self, submission_id: int) -> None:
        super().__init__(style=discord.ButtonStyle.danger, label="Deny", custom_id=f"app_deny:{submission_id}", emoji="❌")
        self.submission_id = submission_id

    async def callback(self, interaction: discord.Interaction) -> None:
        await _resolve(interaction, self.submission_id, "denied")


async def _resolve(interaction: discord.Interaction, submission_id: int, decision: str) -> None:
    if not await staff_mod.is_staff(interaction.user):
        await interaction.response.send_message(view=error("Missing permissions", "You need **Manage Server** or a staff role to review applications."), ephemeral=True)
        return

    submission = await apps.get_submission(submission_id)
    if submission is None:
        await interaction.response.send_message(view=error("Not found", "This submission no longer exists."), ephemeral=True)
        return
    if submission["status"] != "pending":
        await interaction.response.send_message(view=error("Already reviewed", f"This application was already {submission['status']}."), ephemeral=True)
        return

    application = await apps.get_application_by_id(submission["application_id"])
    questions = await apps.get_questions(submission["application_id"])

    await apps.set_submission_status(submission_id, decision, interaction.user.id)

    applicant = interaction.guild.get_member(submission["user_id"])
    if decision == "accepted" and applicant is not None and application["grant_role_id"]:
        role = interaction.guild.get_role(application["grant_role_id"])
        if role is not None:
            try:
                await applicant.add_roles(role, reason=f"Application '{application['name']}' accepted")
            except discord.HTTPException:
                pass

    status_label = "Accepted" if decision == "accepted" else "Denied"
    user_obj = applicant or discord.Object(id=submission["user_id"])
    view = ReviewView(submission_id, application["name"], applicant or interaction.client.get_user(submission["user_id"]) or user_obj, list(zip(questions, submission["answers"])), status=status_label)
    await interaction.response.edit_message(view=view)

    if applicant is not None:
        try:
            await applicant.send(
                view=(success if decision == "accepted" else error)(
                    f"Application {status_label.lower()}", f"Your application for **{application['name']}** in **{interaction.guild.name}** was {status_label.lower()} by {interaction.user}."
                )
            )
        except discord.HTTPException:
            pass


class ApplyButton(discord.ui.Button):
    def __init__(self, application_id: int, label: str = "Apply Now") -> None:
        super().__init__(style=discord.ButtonStyle.primary, label=label, custom_id=f"app_apply:{application_id}", emoji="📋")
        self.application_id = application_id

    async def callback(self, interaction: discord.Interaction) -> None:
        application = await apps.get_application_by_id(self.application_id)
        if application is None or not application["enabled"]:
            await interaction.response.send_message(view=error("Not available", "This application form isn't open right now."), ephemeral=True)
            return
        if await apps.has_pending_submission(application["id"], interaction.user.id):
            await interaction.response.send_message(view=error("Already applied", "You already have a pending application for this form."), ephemeral=True)
            return
        questions = await apps.get_questions(application["id"])
        await interaction.response.send_modal(ApplicationModal(application, questions[:MAX_QUESTIONS]))


class ApplicationPanelView(discord.ui.LayoutView):
    def __init__(self, application: dict, title: str | None = None, description: str | None = None, button_label: str = "Apply Now") -> None:
        super().__init__(timeout=None)
        container = discord.ui.Container(
            discord.ui.TextDisplay(f"### 📋 {title or application['name']}"),
            discord.ui.TextDisplay(description or f"Click below to apply for **{application['name']}**."),
            discord.ui.ActionRow(ApplyButton(application["id"], button_label)),
            accent_color=APPLICATION_COLOR,
        )
        self.add_item(container)


class Applications(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def cog_load(self) -> None:
        for submission in await apps.pending_submissions():
            application = await apps.get_application_by_id(submission["application_id"])
            if application is None:
                continue
            questions = await apps.get_questions(submission["application_id"])
            applicant = self.bot.get_user(submission["user_id"]) or discord.Object(id=submission["user_id"])
            view = ReviewView(submission["id"], application["name"], applicant, list(zip(questions, submission["answers"])))
            self.bot.add_view(view)

        for application in await apps.list_with_panels():
            self.bot.add_view(ApplicationPanelView(application))

    application_group = app_commands.Group(name="application", description="Configure application forms")

    @application_group.command(name="create", description="Create a new application form (up to 5 questions)")
    @app_commands.describe(
        name="Name of this application (e.g. Moderator)",
        channel="Channel submissions get sent to for review",
        question1="First question",
        question2="Second question (optional)",
        question3="Third question (optional)",
        question4="Fourth question (optional)",
        question5="Fifth question (optional)",
        grant_role="Role automatically granted when accepted (optional)",
    )
    @staff_or_manage_guild()
    async def create(
        self,
        interaction: discord.Interaction,
        name: str,
        channel: discord.TextChannel,
        question1: str,
        question2: str | None = None,
        question3: str | None = None,
        question4: str | None = None,
        question5: str | None = None,
        grant_role: discord.Role | None = None,
    ) -> None:
        existing = await apps.get_application(interaction.guild_id, name)
        if existing is not None:
            await interaction.response.send_message(view=error("Already exists", f"An application named **{name}** already exists."), ephemeral=True)
            return
        questions = [q for q in (question1, question2, question3, question4, question5) if q]
        app_id = await apps.create_application(
            interaction.guild_id, name, channel.id, questions, grant_role.id if grant_role else None, interaction.user.id
        )
        await interaction.response.send_message(
            view=success("Application created", f"**{name}** (#{app_id}) created with {len(questions)} question(s). Members can apply with `/apply name:{name}`."), ephemeral=True
        )

    @application_group.command(name="list", description="List this server's application forms")
    @staff_or_manage_guild()
    async def list_applications(self, interaction: discord.Interaction) -> None:
        records = await apps.list_applications(interaction.guild_id)
        if not records:
            await interaction.response.send_message(view=success("No applications", "No application forms have been created yet."), ephemeral=True)
            return
        fields = [(r["name"], f"{'✅ Enabled' if r['enabled'] else '❌ Disabled'} • <#{r['review_channel_id']}>") for r in records]
        await interaction.response.send_message(view=InfoView(title="Applications", fields=fields), ephemeral=True)

    @application_group.command(name="panel", description="Post a button so members can apply without typing a command")
    @app_commands.describe(
        name="Name of the application to post a button for",
        channel="Channel to post the panel in",
        title="Panel title (optional)",
        description="Panel description (optional)",
        button_label="Text on the apply button (optional)",
    )
    @staff_or_manage_guild()
    async def panel(
        self,
        interaction: discord.Interaction,
        name: str,
        channel: discord.TextChannel,
        title: str | None = None,
        description: str | None = None,
        button_label: str = "Apply Now",
    ) -> None:
        application = await apps.get_application(interaction.guild_id, name)
        if application is None:
            await interaction.response.send_message(view=error("Not found", f"No application named **{name}**."), ephemeral=True)
            return
        message = await channel.send(view=ApplicationPanelView(application, title, description, button_label))
        await apps.set_panel_message(application["id"], channel.id, message.id)
        await interaction.response.send_message(view=success("Panel posted", f"Apply button for **{name}** posted in {channel.mention}."), ephemeral=True)

    @panel.autocomplete("name")
    async def _panel_autocomplete(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        records = await apps.list_applications(interaction.guild_id)
        return [app_commands.Choice(name=r["name"], value=r["name"]) for r in records if current.lower() in r["name"].lower()][:25]

    @application_group.command(name="toggle", description="Enable or disable an application form")
    @staff_or_manage_guild()
    async def toggle(self, interaction: discord.Interaction, name: str, enabled: bool) -> None:
        application = await apps.get_application(interaction.guild_id, name)
        if application is None:
            await interaction.response.send_message(view=error("Not found", f"No application named **{name}**."), ephemeral=True)
            return
        await apps.set_enabled(application["id"], enabled)
        await interaction.response.send_message(view=success("Updated", f"**{name}** {'enabled' if enabled else 'disabled'}."), ephemeral=True)

    @application_group.command(name="delete", description="Delete an application form")
    @staff_or_manage_guild()
    async def delete(self, interaction: discord.Interaction, name: str) -> None:
        application = await apps.get_application(interaction.guild_id, name)
        if application is None:
            await interaction.response.send_message(view=error("Not found", f"No application named **{name}**."), ephemeral=True)
            return
        await apps.delete_application(application["id"])
        await interaction.response.send_message(view=success("Deleted", f"**{name}** has been deleted."), ephemeral=True)

    @toggle.autocomplete("name")
    @delete.autocomplete("name")
    async def _name_autocomplete(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        records = await apps.list_applications(interaction.guild_id)
        return [app_commands.Choice(name=r["name"], value=r["name"]) for r in records if current.lower() in r["name"].lower()][:25]

    @app_commands.command(name="apply", description="Apply to an application form")
    @app_commands.describe(name="Name of the application to apply to")
    async def apply(self, interaction: discord.Interaction, name: str) -> None:
        application = await apps.get_application(interaction.guild_id, name)
        if application is None or not application["enabled"]:
            await interaction.response.send_message(view=error("Not available", f"No open application named **{name}**."), ephemeral=True)
            return
        if await apps.has_pending_submission(application["id"], interaction.user.id):
            await interaction.response.send_message(view=error("Already applied", "You already have a pending application for this form."), ephemeral=True)
            return
        questions = await apps.get_questions(application["id"])
        await interaction.response.send_modal(ApplicationModal(application, questions[:MAX_QUESTIONS]))

    @apply.autocomplete("name")
    async def _apply_autocomplete(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        records = await apps.list_applications(interaction.guild_id)
        return [app_commands.Choice(name=r["name"], value=r["name"]) for r in records if r["enabled"] and current.lower() in r["name"].lower()][:25]

    async def cog_app_command_error(self, interaction: discord.Interaction, exc: app_commands.AppCommandError) -> None:
        if isinstance(exc, (app_commands.MissingPermissions, NotStaff)):
            await interaction.response.send_message(view=error("Missing permissions", str(exc) or "You need **Manage Server** or a staff role to do this."), ephemeral=True)
            return
        raise exc


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Applications(bot))
