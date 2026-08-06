from pathlib import Path
import sqlite3
import time

import discord


ROLE_APPLICATION_CHANNEL = "📌-rollen"
REVIEW_CHANNEL_NAME = "📧-rollen-anträge"

# Nur Rollen mit ihren echten Discord-IDs eintragen.
APPLICABLE_ROLE_IDS = {
    1534841235439878304,  # Support-Team
    1534840060699082853,  # Moderator
}

# Optional: beantragte Rollen können eine Vorrolle verlangen.
# Format: beantragte_rolle_id: erforderliche_rolle_id
REQUIRED_ROLES = {
    1534841235439878304: 1534840060699082853,
}

DATABASE_PATH = Path(__file__).resolve().parent.parent / "bot_data.sqlite3"


def claim_role_application_command(message_id: int) -> bool:
    """Verarbeitet einen !bewerben-Befehl nur einmal, auch bei Doppelstarts."""
    connection = sqlite3.connect(DATABASE_PATH, timeout=5)
    try:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS processed_role_application_commands (
                    message_id INTEGER PRIMARY KEY,
                    created_at INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                "DELETE FROM processed_role_application_commands WHERE created_at < ?",
                (int(time.time()) - 60 * 60 * 24,),
            )
            connection.execute(
                "INSERT INTO processed_role_application_commands (message_id, created_at) VALUES (?, ?)",
                (message_id, int(time.time())),
            )
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        connection.close()


def claim_role_removal_command(message_id: int) -> bool:
    """Verarbeitet einen !entziehen-Befehl nur einmal, auch bei Doppelstarts."""
    connection = sqlite3.connect(DATABASE_PATH, timeout=5)
    try:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS processed_role_removal_commands (
                    message_id INTEGER PRIMARY KEY,
                    created_at INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                "DELETE FROM processed_role_removal_commands WHERE created_at < ?",
                (int(time.time()) - 60 * 60 * 24,),
            )
            connection.execute(
                "INSERT INTO processed_role_removal_commands (message_id, created_at) VALUES (?, ?)",
                (message_id, int(time.time())),
            )
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        connection.close()


def is_staff(member: discord.Member) -> bool:
    return (
        member.guild_permissions.administrator
        or member.guild_permissions.manage_roles
    )


class ApplicationDecisionView(discord.ui.View):
    def __init__(self, applicant_id: int, role_id: int):
        super().__init__(timeout=60 * 60 * 24 * 7)
        self.applicant_id = applicant_id
        self.role_id = role_id

    async def get_data(self, interaction: discord.Interaction):
        if interaction.guild is None or not is_staff(interaction.user):
            await interaction.response.send_message(
                "Dafür benötigst du die Berechtigung **Rollen verwalten**.",
                ephemeral=True,
            )
            return None

        applicant = interaction.guild.get_member(self.applicant_id)
        role = interaction.guild.get_role(self.role_id)
        bot_member = interaction.guild.me

        if applicant is None or role is None or bot_member is None:
            await interaction.response.send_message(
                "Nutzer oder Rolle wurde nicht gefunden.",
                ephemeral=True,
            )
            return None

        if role.id not in APPLICABLE_ROLE_IDS or role >= bot_member.top_role:
            await interaction.response.send_message(
                "Diese Rolle kann der Bot nicht vergeben.",
                ephemeral=True,
            )
            return None

        return applicant, role

    async def finish(
        self,
        interaction: discord.Interaction,
        title: str,
        color: discord.Color,
    ):
        for child in self.children:
            child.disabled = True

        embed = interaction.message.embeds[0]
        embed.title = title
        embed.color = color
        embed.add_field(
            name="Entschieden von",
            value=interaction.user.mention,
            inline=False,
        )
        await interaction.message.edit(embed=embed, view=self)

    @discord.ui.button(label="Annehmen", emoji="✅", style=discord.ButtonStyle.success)
    async def approve(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        data = await self.get_data(interaction)
        if data is None:
            return

        applicant, role = data
        await interaction.response.defer(ephemeral=True)

        if role in applicant.roles:
            await interaction.followup.send(
                "Diese Person besitzt die Rolle bereits.",
                ephemeral=True,
            )
            return

        await applicant.add_roles(
            role,
            reason=f"Bewerbung angenommen von {interaction.user}",
        )
        await self.finish(
            interaction,
            "✅ Rollenbewerbung angenommen",
            discord.Color.green(),
        )

        try:
            await applicant.send(
                f"✅ Deine Bewerbung für **{role.name}** auf "
                f"**{interaction.guild.name}** wurde angenommen."
            )
        except discord.Forbidden:
            pass

        await interaction.followup.send(
            f"{applicant.mention} hat {role.mention} erhalten.",
            ephemeral=True,
        )

    @discord.ui.button(label="Ablehnen", emoji="❌", style=discord.ButtonStyle.danger)
    async def decline(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        data = await self.get_data(interaction)
        if data is None:
            return

        applicant, role = data
        await interaction.response.defer(ephemeral=True)
        await self.finish(
            interaction,
            "❌ Rollenbewerbung abgelehnt",
            discord.Color.red(),
        )

        try:
            await applicant.send(
                f"❌ Deine Bewerbung für **{role.name}** auf "
                f"**{interaction.guild.name}** wurde abgelehnt."
            )
        except discord.Forbidden:
            pass

        await interaction.followup.send("Bewerbung abgelehnt.", ephemeral=True)


class ApplicationModal(discord.ui.Modal, title="Rollenbewerbung"):
    reason = discord.ui.TextInput(
        label="Warum möchtest du diese Rolle?",
        placeholder="Beschreibe kurz deine Erfahrung und Motivation …",
        style=discord.TextStyle.paragraph,
        min_length=15,
        max_length=1000,
        required=True,
    )

    def __init__(self, role_id: int):
        super().__init__()
        self.role_id = role_id

    async def on_submit(self, interaction: discord.Interaction):
        if interaction.guild is None:
            return

        guild = interaction.guild
        role = guild.get_role(self.role_id)
        applicant = guild.get_member(interaction.user.id)
        bot_member = guild.me

        if role is None or role.id not in APPLICABLE_ROLE_IDS:
            await interaction.response.send_message(
                "Diese Rolle ist nicht mehr verfügbar.", ephemeral=True
            )
            return

        if applicant is None or bot_member is None or role >= bot_member.top_role:
            await interaction.response.send_message(
                "Die Rolle kann aktuell nicht vergeben werden.", ephemeral=True
            )
            return

        if role in applicant.roles:
            await interaction.response.send_message(
                "Du besitzt diese Rolle bereits.", ephemeral=True
            )
            return

        required_role_id = REQUIRED_ROLES.get(role.id)
        if required_role_id and required_role_id not in {item.id for item in applicant.roles}:
            required_role = guild.get_role(required_role_id)
            required_name = required_role.mention if required_role else "die Vorrolle"
            await interaction.response.send_message(
                f"Für {role.mention} benötigst du zuerst {required_name}.",
                ephemeral=True,
            )
            return

        review_channel = discord.utils.get(guild.text_channels, name=REVIEW_CHANNEL_NAME)
        if review_channel is None:
            await interaction.response.send_message(
                f"Der Prüfkanal `{REVIEW_CHANNEL_NAME}` fehlt.", ephemeral=True
            )
            return

        embed = discord.Embed(
            title="📌 Neue Rollenbewerbung",
            color=discord.Color.orange(),
            timestamp=discord.utils.utcnow(),
        )
        embed.add_field(
            name="Bewerber",
            value=f"{applicant.mention}\n`{applicant.id}`",
            inline=False,
        )
        embed.add_field(name="Beantragte Rolle", value=role.mention, inline=False)
        embed.add_field(name="Begründung", value=self.reason.value, inline=False)
        embed.set_thumbnail(url=applicant.display_avatar.url)

        await review_channel.send(
            embed=embed,
            view=ApplicationDecisionView(applicant.id, role.id),
        )
        await interaction.response.send_message(
            f"✅ Deine Bewerbung für {role.mention} wurde eingereicht.",
            ephemeral=True,
        )


class RoleSelect(discord.ui.Select):
    def __init__(self, applicant_id: int, roles: list[discord.Role]):
        options = [
            discord.SelectOption(
                label=role.name[:100],
                value=str(role.id),
                description="Für diese Rolle bewerben",
            )
            for role in roles
        ]
        super().__init__(
            placeholder="Wähle die gewünschte Rolle …",
            min_values=1,
            max_values=1,
            options=options,
        )
        self.applicant_id = applicant_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.applicant_id:
            await interaction.response.send_message(
                "Dieses Bewerbungsmenü gehört nicht dir.", ephemeral=True
            )
            return

        await interaction.response.send_modal(ApplicationModal(int(self.values[0])))


class RoleSelectView(discord.ui.View):
    def __init__(self, applicant_id: int, roles: list[discord.Role]):
        super().__init__(timeout=300)
        self.add_item(RoleSelect(applicant_id, roles))


async def send_role_application(message: discord.Message):
    if message.guild is None:
        return

    if message.channel.name != ROLE_APPLICATION_CHANNEL:
        await message.channel.send(
            f"Bitte nutze Bewerbungen im Kanal `{ROLE_APPLICATION_CHANNEL}`."
        )
        return

    if not claim_role_application_command(message.id):
        return

    roles = [message.guild.get_role(role_id) for role_id in APPLICABLE_ROLE_IDS]
    roles = [
        role
        for role in roles
        if role is not None
        and not role.managed
        and not role.is_default()
        and not role.permissions.administrator
    ]

    if not roles:
        await message.channel.send(
            "Es sind noch keine beantragbaren Rollen eingerichtet."
        )
        return

    if len(roles) > 25:
        await message.channel.send(
            "Es können maximal 25 Rollen im Auswahlmenü angezeigt werden."
        )
        return

    await message.channel.send(
        f"{message.author.mention}, wähle zuerst die Rolle aus:",
        view=RoleSelectView(message.author.id, roles),
        delete_after=300,
    )


def removable_roles(
    guild: discord.Guild,
    requester: discord.Member,
    member: discord.Member,
) -> list[discord.Role]:
    """Gibt nur Rollen zurück, die der Bot und die anfragende Person entfernen dürfen."""
    bot_member = guild.me
    if bot_member is None:
        return []

    return [
        role
        for role in member.roles
        if not role.is_default()
        and not role.managed
        and role < bot_member.top_role
        and (
            requester.id == guild.owner_id
            or role < requester.top_role
        )
    ]


class RoleRemovalConfirmView(discord.ui.View):
    def __init__(self, requester_id: int, member_id: int, role_id: int):
        super().__init__(timeout=120)
        self.requester_id = requester_id
        self.member_id = member_id
        self.role_id = role_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.requester_id:
            return True
        await interaction.response.send_message(
            "Dieses Entfernungsfenster gehört nicht dir.", ephemeral=True
        )
        return False

    @discord.ui.button(label="Rolle endgültig entziehen", emoji="🗑️", style=discord.ButtonStyle.danger)
    async def confirm(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if interaction.guild is None:
            return

        requester = interaction.guild.get_member(self.requester_id)
        member = interaction.guild.get_member(self.member_id)
        role = interaction.guild.get_role(self.role_id)
        bot_member = interaction.guild.me

        if requester is None or member is None or role is None or bot_member is None:
            await interaction.response.edit_message(
                content="Nutzer oder Rolle wurde nicht gefunden.", view=None
            )
            return

        if role not in removable_roles(interaction.guild, requester, member):
            await interaction.response.edit_message(
                content="Diese Rolle kann nicht entfernt werden.", view=None
            )
            return

        await member.remove_roles(
            role,
            reason=f"Rolle entzogen von {interaction.user}",
        )
        await interaction.response.edit_message(
            content=f"✅ {role.mention} wurde {member.mention} entzogen.",
            view=None,
        )


class RoleRemovalSelect(discord.ui.Select):
    def __init__(
        self,
        requester_id: int,
        member_id: int,
        roles: list[discord.Role],
    ):
        super().__init__(
            placeholder="Wähle die zu entziehende Rolle …",
            min_values=1,
            max_values=1,
            options=[
                discord.SelectOption(label=role.name[:100], value=str(role.id))
                for role in roles
            ],
        )
        self.requester_id = requester_id
        self.member_id = member_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.requester_id:
            await interaction.response.send_message(
                "Dieses Entfernungsfenster gehört nicht dir.", ephemeral=True
            )
            return

        role = interaction.guild.get_role(int(self.values[0]))
        member = interaction.guild.get_member(self.member_id)
        if role is None or member is None:
            await interaction.response.edit_message(
                content="Nutzer oder Rolle wurde nicht gefunden.", view=None
            )
            return

        await interaction.response.edit_message(
            content=(
                f"⚠️ Möchtest du {role.mention} wirklich von {member.mention} entfernen?"
            ),
            view=RoleRemovalConfirmView(
                self.requester_id,
                self.member_id,
                role.id,
            ),
        )


class RoleRemovalUserSelect(discord.ui.UserSelect):
    def __init__(self, requester_id: int):
        super().__init__(
            placeholder="Wähle die Person aus …",
            min_values=1,
            max_values=1,
        )
        self.requester_id = requester_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.requester_id:
            await interaction.response.send_message(
                "Dieses Entfernungsfenster gehört nicht dir.", ephemeral=True
            )
            return

        if interaction.guild is None:
            return

        requester = interaction.guild.get_member(self.requester_id)
        member = interaction.guild.get_member(self.values[0].id)
        if requester is None or member is None:
            await interaction.response.edit_message(
                content="Die Person wurde nicht gefunden.", view=None
            )
            return

        roles = removable_roles(interaction.guild, requester, member)
        if not roles:
            await interaction.response.edit_message(
                content=f"Bei {member.mention} kann keine Rolle entfernt werden.",
                view=None,
            )
            return

        if len(roles) > 25:
            roles = roles[:25]

        view = discord.ui.View(timeout=120)
        view.add_item(RoleRemovalSelect(requester.id, member.id, roles))
        await interaction.response.edit_message(
            content=f"Wähle die Rolle, die {member.mention} verlieren soll:",
            view=view,
        )


class RoleRemovalUserView(discord.ui.View):
    def __init__(self, requester_id: int):
        super().__init__(timeout=120)
        self.add_item(RoleRemovalUserSelect(requester_id))


async def remove_role_from_member(message: discord.Message):
    """Startet den geführten Ablauf für !entziehen."""
    if message.guild is None:
        return

    if not is_staff(message.author):
        await message.channel.send("Dafür benötigst du die Berechtigung **Rollen verwalten**.")
        return

    if not claim_role_removal_command(message.id):
        return

    await message.channel.send(
        f"{message.author.mention}, wähle zuerst die Person aus:",
        view=RoleRemovalUserView(message.author.id),
        delete_after=120,
    )
