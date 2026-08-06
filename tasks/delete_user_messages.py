from datetime import timedelta
from pathlib import Path
import sqlite3
import time

import discord


DATABASE_PATH = Path(__file__).resolve().parent.parent / "bot_data.sqlite3"


def claim_delete_command(message_id: int) -> bool:
    """Reserviert einen Discord-Befehl genau einmal – auch über Bot-Prozesse hinweg."""
    connection = sqlite3.connect(DATABASE_PATH, timeout=5)
    try:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS processed_delete_commands (
                    message_id INTEGER PRIMARY KEY,
                    created_at INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                "DELETE FROM processed_delete_commands WHERE created_at < ?",
                (int(time.time()) - 60 * 60 * 24,),
            )
            connection.execute(
                "INSERT INTO processed_delete_commands (message_id, created_at) VALUES (?, ?)",
                (message_id, int(time.time())),
            )
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        connection.close()


class DeleteAllPeriodView(discord.ui.View):
    """Zeitraum-Auswahl für das Löschen aller Nachrichten eines Channels."""

    PERIODS = {
        "3600": "letzten Stunde",
        "21600": "letzten 6 Stunden",
        "86400": "letzten 24 Stunden",
        "259200": "letzten 3 Tagen",
        "604800": "letzten 7 Tagen",
        "1209600": "letzten 14 Tagen",
    }

    def __init__(self, administrator_id: int, channel: discord.TextChannel):
        super().__init__(timeout=60)
        self.administrator_id = administrator_id
        self.channel = channel
        self.selected_seconds: int | None = None

        self.period_select = discord.ui.Select(
            placeholder="Zeitraum auswählen …",
            options=[
                discord.SelectOption(label="Letzte Stunde", value="3600"),
                discord.SelectOption(label="Letzte 6 Stunden", value="21600"),
                discord.SelectOption(label="Letzte 24 Stunden", value="86400"),
                discord.SelectOption(label="Letzte 3 Tage", value="259200"),
                discord.SelectOption(label="Letzte 7 Tage", value="604800"),
                discord.SelectOption(label="Letzte 14 Tage", value="1209600"),
            ],
        )
        self.period_select.callback = self.select_period
        self.add_item(self.period_select)

        self.confirm_button = discord.ui.Button(
            label="Löschen bestätigen",
            style=discord.ButtonStyle.danger,
            disabled=True,
        )
        self.confirm_button.callback = self.confirm_deletion
        self.add_item(self.confirm_button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.administrator_id:
            return True

        await interaction.response.send_message(
            "Nur die Person, die den Löschbefehl ausgeführt hat, kann das bestätigen.",
            ephemeral=True,
        )
        return False

    async def select_period(self, interaction: discord.Interaction) -> None:
        self.selected_seconds = int(self.period_select.values[0])
        self.confirm_button.disabled = False
        period_name = self.PERIODS[str(self.selected_seconds)]
        await interaction.response.edit_message(
            content=(
                f"⚠️ Du löschst **alle Nachrichten** im aktuellen Channel aus den "
                f"{period_name}. Klicke zur Bestätigung auf den roten Button."
            ),
            view=self,
        )

    async def confirm_deletion(self, interaction: discord.Interaction) -> None:
        if self.selected_seconds is None:
            await interaction.response.send_message(
                "Wähle zuerst einen Zeitraum aus.", ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        cutoff = discord.utils.utcnow() - timedelta(seconds=self.selected_seconds)

        try:
            deleted = await self.channel.purge(
                limit=None,
                after=cutoff,
                reason=f"Channel-Bereinigung durch {interaction.user}.",
            )
        except discord.Forbidden:
            await interaction.followup.send(
                "Der Bot benötigt die Berechtigung **Nachrichten verwalten**.",
                ephemeral=True,
            )
            return
        except discord.HTTPException:
            await interaction.followup.send(
                "Die Nachrichten konnten gerade nicht gelöscht werden.", ephemeral=True
            )
            return

        self.stop()
        await interaction.followup.send(
            f"✅ {len(deleted)} Nachrichten aus den {self.PERIODS[str(self.selected_seconds)]} gelöscht.",
            ephemeral=True,
        )


class DeleteUserConfirmView(discord.ui.View):
    def __init__(self, administrator_id: int, channel: discord.TextChannel, user_id: int, limit: int):
        super().__init__(timeout=120)
        self.administrator_id = administrator_id
        self.channel = channel
        self.user_id = user_id
        self.limit = limit

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.administrator_id:
            return True
        await interaction.response.send_message("Dieses Fenster gehört nicht dir.", ephemeral=True)
        return False

    @discord.ui.button(label="Löschen bestätigen", emoji="🗑️", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        member = interaction.guild.get_member(self.user_id) if interaction.guild else None
        if member is None:
            await interaction.response.edit_message(content="Der Nutzer wurde nicht gefunden.", view=None)
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            deleted = await self.channel.purge(
                limit=self.limit,
                check=lambda item: item.author.id == self.user_id,
                reason=f"Nachrichten von {member} durch {interaction.user} gelöscht.",
            )
        except discord.Forbidden:
            await interaction.followup.send(
                "Der Bot benötigt die Berechtigung **Nachrichten verwalten**.",
                ephemeral=True,
            )
            return

        await interaction.message.edit(
            content=f"✅ Löschung für {member.mention} abgeschlossen.", view=None
        )
        await interaction.followup.send(
            f"{len(deleted)} Nachrichten von {member.display_name} gelöscht.",
            ephemeral=True,
        )


class DeleteCountSelect(discord.ui.Select):
    def __init__(self, administrator_id: int, channel: discord.TextChannel, user_id: int):
        super().__init__(
            placeholder="Anzahl der zu prüfenden Nachrichten …",
            min_values=1,
            max_values=1,
            options=[
                discord.SelectOption(label="Letzte 10 Nachrichten", value="10"),
                discord.SelectOption(label="Letzte 25 Nachrichten", value="25"),
                discord.SelectOption(label="Letzte 50 Nachrichten", value="50"),
                discord.SelectOption(label="Letzte 100 Nachrichten", value="100"),
            ],
        )
        self.administrator_id = administrator_id
        self.channel = channel
        self.user_id = user_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.administrator_id:
            await interaction.response.send_message("Dieses Fenster gehört nicht dir.", ephemeral=True)
            return
        member = interaction.guild.get_member(self.user_id) if interaction.guild else None
        if member is None:
            await interaction.response.edit_message(content="Der Nutzer wurde nicht gefunden.", view=None)
            return
        limit = int(self.values[0])
        await interaction.response.edit_message(
            content=(
                f"⚠️ Möchtest du Nachrichten von {member.mention} unter den letzten "
                f"**{limit}** Nachrichten wirklich löschen?"
            ),
            view=DeleteUserConfirmView(self.administrator_id, self.channel, member.id, limit),
        )


class DeleteUserSelect(discord.ui.UserSelect):
    def __init__(self, administrator_id: int, channel: discord.TextChannel):
        super().__init__(placeholder="Wähle den Nutzer aus …", min_values=1, max_values=1)
        self.administrator_id = administrator_id
        self.channel = channel

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.administrator_id:
            await interaction.response.send_message("Dieses Fenster gehört nicht dir.", ephemeral=True)
            return
        member = interaction.guild.get_member(self.values[0].id) if interaction.guild else None
        if member is None:
            await interaction.response.edit_message(content="Der Nutzer wurde nicht gefunden.", view=None)
            return
        view = discord.ui.View(timeout=120)
        view.add_item(DeleteCountSelect(self.administrator_id, self.channel, member.id))
        await interaction.response.edit_message(
            content=f"Wähle die Anzahl der Nachrichten von {member.mention}:", view=view
        )


class DeleteModeSelect(discord.ui.Select):
    def __init__(self, administrator_id: int, channel: discord.TextChannel):
        super().__init__(
            placeholder="Was möchtest du löschen? …",
            min_values=1,
            max_values=1,
            options=[
                discord.SelectOption(label="Nachrichten einer Person", value="member"),
                discord.SelectOption(label="Alle Nachrichten im Channel", value="all"),
            ],
        )
        self.administrator_id = administrator_id
        self.channel = channel

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.administrator_id:
            await interaction.response.send_message("Dieses Fenster gehört nicht dir.", ephemeral=True)
            return
        if self.values[0] == "all":
            await interaction.response.edit_message(
                content="⚠️ **Alle Nachrichten im aktuellen Channel löschen**\nWähle den Zeitraum aus.",
                view=DeleteAllPeriodView(self.administrator_id, self.channel),
            )
            return
        view = discord.ui.View(timeout=120)
        view.add_item(DeleteUserSelect(self.administrator_id, self.channel))
        await interaction.response.edit_message(
            content="Wähle die Person aus, deren Nachrichten gelöscht werden sollen:",
            view=view,
        )


async def send_delete_menu(message: discord.Message) -> None:
    if not message.author.guild_permissions.administrator:
        await message.channel.send("Du hast keine Berechtigung dafür.")
        return
    if not isinstance(message.channel, discord.TextChannel):
        await message.channel.send("Dieser Befehl funktioniert nur in Text-Channels.")
        return
    view = discord.ui.View(timeout=120)
    view.add_item(DeleteModeSelect(message.author.id, message.channel))
    await message.channel.send(
        f"{message.author.mention}, wähle die Löschart aus:", view=view
    )


async def delete_user_messages(message: discord.Message) -> None:
    if not message.author.guild_permissions.administrator:
        await message.channel.send("Du hast keine Berechtigung dafür.")
        return

    # Verhindert doppelte Antworten, wenn derselbe Bot versehentlich mehrfach läuft.
    if not claim_delete_command(message.id):
        return

    parts = message.content.split()
    if len(parts) < 2:
        await message.channel.send(
            "Nutze `!delete @User [Anzahl]` oder `!delete @all` für alle Nachrichten "
            "in einem auswählbaren Zeitraum."
        )
        return

    if parts[1].lower() in {"@all", "all"}:
        if not isinstance(message.channel, discord.TextChannel):
            await message.channel.send("Dieser Befehl funktioniert nur in Text-Channels.")
            return

        await message.channel.send(
            "⚠️ **Alle Nachrichten im aktuellen Channel löschen**\n"
            "Wähle zuerst einen Zeitraum aus.",
            view=DeleteAllPeriodView(message.author.id, message.channel),
        )
        return

    if not message.mentions:
        await message.channel.send(
            "Bitte erwähne einen Benutzer. Beispiel: `!delete @User 10`"
        )
        return

    mentioned_user = message.mentions[0]
    try:
        limit = int(parts[2]) if len(parts) >= 3 else 10
    except ValueError:
        await message.channel.send(
            "Bitte gib eine gültige Zahl für die Anzahl der Nachrichten an."
        )
        return

    if limit < 1 or limit > 100:
        await message.channel.send("Die Anzahl muss zwischen 1 und 100 liegen.")
        return

    deleted = await message.channel.purge(
        limit=limit,
        check=lambda msg: msg.author == mentioned_user,
        reason=f"Nachrichten von {mentioned_user} durch {message.author} gelöscht.",
    )
    await message.channel.send(
        f"{len(deleted)} Nachrichten von {mentioned_user.display_name} gelöscht.",
        delete_after=5,
    )
