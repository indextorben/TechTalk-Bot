import discord

from tasks.poll import create_poll_from_values
from tasks.stats import send_user_stats
from tasks.tech_quiz import send_tech_quiz
from tasks.xp import send_rank


class MemberSelect(discord.ui.UserSelect):
    def __init__(self, owner_id: int, source_message: discord.Message, action: str):
        super().__init__(placeholder="Wähle ein Mitglied aus …", min_values=1, max_values=1)
        self.owner_id = owner_id
        self.source_message = source_message
        self.action = action

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Dieses Fenster gehört nicht dir.", ephemeral=True)
            return
        member = interaction.guild.get_member(self.values[0].id) if interaction.guild else None
        if member is None:
            await interaction.response.edit_message(content="Mitglied wurde nicht gefunden.", view=None)
            return
        await interaction.response.edit_message(content=f"✅ Auswahl: {member.mention}", view=None)
        if self.action == "stats":
            await send_user_stats(self.source_message, member)
        else:
            await send_rank(self.source_message, member)


class MemberSelectView(discord.ui.View):
    def __init__(self, owner_id: int, source_message: discord.Message, action: str):
        super().__init__(timeout=120)
        self.add_item(MemberSelect(owner_id, source_message, action))


async def send_stats_menu(message: discord.Message):
    await message.channel.send(
        f"{message.author.mention}, wähle das Mitglied für die Statistiken aus:",
        view=MemberSelectView(message.author.id, message, "stats"),
    )


async def send_rank_menu(message: discord.Message):
    await message.channel.send(
        f"{message.author.mention}, wähle das Mitglied für den Rang aus:",
        view=MemberSelectView(message.author.id, message, "rank"),
    )


class QuizStartView(discord.ui.View):
    def __init__(self, owner_id: int, source_message: discord.Message):
        super().__init__(timeout=120)
        self.owner_id = owner_id
        self.source_message = source_message

    @discord.ui.button(label="Quiz starten", emoji="🧠", style=discord.ButtonStyle.primary)
    async def start(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Dieses Fenster gehört nicht dir.", ephemeral=True)
            return
        await interaction.response.edit_message(content="✅ Quiz wurde gestartet.", view=None)
        await send_tech_quiz(self.source_message)


async def send_quiz_menu(message: discord.Message):
    await message.channel.send(
        f"{message.author.mention}, starte das Tech-Quiz:",
        view=QuizStartView(message.author.id, message),
    )


class PollModal(discord.ui.Modal, title="Neue Umfrage"):
    question = discord.ui.TextInput(label="Frage", max_length=200)
    option_one = discord.ui.TextInput(label="Antwort 1", max_length=80)
    option_two = discord.ui.TextInput(label="Antwort 2", max_length=80)
    option_three = discord.ui.TextInput(label="Antwort 3 (optional)", required=False, max_length=80)
    option_four = discord.ui.TextInput(label="Antwort 4 (optional)", required=False, max_length=80)

    async def on_submit(self, interaction: discord.Interaction):
        options = [
            item.value.strip()
            for item in (self.option_one, self.option_two, self.option_three, self.option_four)
            if item.value.strip()
        ]
        await create_poll_from_values(interaction.channel, self.question.value.strip(), options)
        await interaction.response.send_message("✅ Umfrage wurde erstellt.", ephemeral=True)


class PollStartView(discord.ui.View):
    def __init__(self, owner_id: int):
        super().__init__(timeout=120)
        self.owner_id = owner_id

    @discord.ui.button(label="Umfrage erstellen", emoji="📊", style=discord.ButtonStyle.primary)
    async def start(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Dieses Fenster gehört nicht dir.", ephemeral=True)
            return
        await interaction.response.send_modal(PollModal())


async def send_poll_menu(message: discord.Message):
    await message.channel.send(
        f"{message.author.mention}, öffne den Umfrage-Editor:",
        view=PollStartView(message.author.id),
    )
