"""Interaktive Erstauswahl für neue TechTalk-Mitglieder."""

import discord


START_CHANNEL_NAME = "start"
APPLICATION_LOG_CHANNEL_NAME = "📌-rollen"

# Rolle erstellen → Entwicklermodus in Discord aktivieren → Rechtsklick auf die
# Rolle → „ID kopieren“. Die 0-Werte anschließend durch die echten IDs ersetzen.
CHANNEL_ROLES = [
    (0, "💻 Programmierung"),
    (0, "🎮 Gaming"),
    (0, "🤖 KI & Technik"),
    (0, "🎨 Design"),
]


def configured_channel_roles() -> list[tuple[int, str]]:
    """Gibt nur Rollen zurück, deren IDs bereits konfiguriert wurden."""
    return [(role_id, label) for role_id, label in CHANNEL_ROLES if role_id > 0]


class WhyHereModal(discord.ui.Modal, title="Willkommen bei TechTalk"):
    reason = discord.ui.TextInput(
        label="Warum möchtest du auf dem Server sein?",
        placeholder="Zum Beispiel: Ich möchte programmieren lernen und mich austauschen.",
        style=discord.TextStyle.paragraph,
        min_length=10,
        max_length=500,
        required=True,
    )

    def __init__(self, selected_role_ids: list[int]):
        super().__init__()
        self.selected_role_ids = selected_role_ids

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return

        guild = interaction.guild
        member = interaction.user
        configured_roles = configured_channel_roles()
        selectable_roles = [
            guild.get_role(role_id)
            for role_id, _ in configured_roles
            if guild.get_role(role_id) is not None
        ]
        selected_roles = [
            guild.get_role(role_id)
            for role_id in self.selected_role_ids
            if guild.get_role(role_id) is not None
        ]

        roles_to_remove = [
            role
            for role in selectable_roles
            if role in member.roles and role not in selected_roles
        ]

        try:
            if roles_to_remove:
                await member.remove_roles(
                    *roles_to_remove,
                    reason="Channel-Auswahl geändert",
                )
            if selected_roles:
                await member.add_roles(
                    *selected_roles,
                    reason="Channel-Auswahl beim Onboarding",
                )
        except discord.Forbidden:
            await interaction.response.send_message(
                "Ich kann diese Rollen nicht vergeben. Meine Bot-Rolle muss über "
                "den auswählbaren Rollen stehen.",
                ephemeral=True,
            )
            return

        log_channel = discord.utils.get(
            guild.text_channels,
            name=APPLICATION_LOG_CHANNEL_NAME,
        )
        if log_channel is not None:
            embed = discord.Embed(
                title="📝 Neue Server-Vorstellung",
                color=discord.Color.blurple(),
            )
            embed.add_field(name="Mitglied", value=member.mention, inline=False)
            embed.add_field(
                name="Ausgewählte Bereiche",
                value=", ".join(role.mention for role in selected_roles) or "Keine Auswahl",
                inline=False,
            )
            embed.add_field(
                name="Warum auf dem Server?",
                value=self.reason.value,
                inline=False,
            )
            await log_channel.send(embed=embed)

        await interaction.response.send_message(
            "✅ Danke! Deine Channel-Auswahl wurde gespeichert.",
            ephemeral=True,
        )


class ChannelRoleSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label=label, value=str(role_id))
            for role_id, label in configured_channel_roles()
        ]
        super().__init__(
            placeholder="Welche Bereiche interessieren dich?",
            min_values=1,
            max_values=len(options),
            options=options,
            custom_id="techtalk_channel_role_select",
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_modal(
            WhyHereModal([int(role_id) for role_id in self.values])
        )


class ChannelRoleView(discord.ui.View):
    def __init__(self):
        # Die View bleibt mit fester custom_id auch nach Bot-Neustarts nutzbar.
        super().__init__(timeout=None)
        self.add_item(ChannelRoleSelect())


async def send_onboarding_prompt(message: discord.Message) -> bool:
    """Sendet das Auswahl-Panel; Rückgabewert sagt, ob der Befehl behandelt wurde."""
    if message.content != "!start":
        return False

    if message.guild is None or not isinstance(message.author, discord.Member):
        return True

    if not message.author.guild_permissions.administrator:
        await message.channel.send("Dafür fehlen dir die Rechte.")
        return True

    if getattr(message.channel, "name", None) != START_CHANNEL_NAME:
        await message.channel.send(
            f"Nutze diesen Befehl bitte im Channel `{START_CHANNEL_NAME}`."
        )
        return True

    if not configured_channel_roles():
        await message.channel.send(
            "Die Channel-Rollen sind noch nicht konfiguriert. Ergänze zuerst "
            "ihre IDs in `tasks/onboarding.py`."
        )
        return True

    embed = discord.Embed(
        title="👋 Willkommen bei TechTalk",
        description=(
            "Wähle die Themen aus, die dich interessieren. Anschließend fragen "
            "wir kurz, weshalb du auf dem Server bist."
        ),
        color=discord.Color.blurple(),
    )
    await message.channel.send(embed=embed, view=ChannelRoleView())
    return True
