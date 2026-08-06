"""Taegliches interaktives Tech-Quiz fuer den Discord-Server."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import discord


DATABASE_PATH = Path(__file__).resolve().parent.parent / "bot_data.sqlite3"
QUIZ_XP = 75

# Neue Fragen lassen sich einfach nach demselben Muster ergaenzen.
QUESTIONS = (
    {
        "question": "Welche Datenstruktur arbeitet nach dem Prinzip LIFO?",
        "answers": ("Queue", "Stack", "Tree", "Graph"),
        "correct": 1,
        "explanation": "LIFO bedeutet ‚Last In, First Out‘ – genau das Prinzip eines Stacks.",
    },
    {
        "question": "Wofuer steht HTTP?",
        "answers": (
            "HyperText Transfer Protocol",
            "High Transfer Text Process",
            "Host Transmission Type Program",
            "Hyperlink Terminal Transfer Path",
        ),
        "correct": 0,
        "explanation": "HTTP ist das HyperText Transfer Protocol, das Grundprotokoll des Webs.",
    },
    {
        "question": "Welche SQL-Anweisung liest Daten aus einer Tabelle?",
        "answers": ("INSERT", "UPDATE", "SELECT", "DELETE"),
        "correct": 2,
        "explanation": "Mit SELECT werden Datensaetze abgefragt.",
    },
    {
        "question": "Was beschreibt die Big-O-Notation?",
        "answers": (
            "Die Speicheradresse einer Variable",
            "Die Skalierung des Ressourcenbedarfs eines Algorithmus",
            "Die Anzahl der Fehler in einem Programm",
            "Die Groesse einer Datenbank",
        ),
        "correct": 1,
        "explanation": "Big O beschreibt meist, wie Laufzeit oder Speicherverbrauch mit der Eingabegroesse wachsen.",
    },
    {
        "question": "Welche Git-Anweisung erstellt einen neuen lokalen Branch?",
        "answers": ("git merge", "git branch", "git pull", "git clone"),
        "correct": 1,
        "explanation": "`git branch <name>` legt einen lokalen Branch an.",
    },
)


def _connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE_PATH)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS quiz_attempts (
            guild_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            quiz_day TEXT NOT NULL,
            PRIMARY KEY (guild_id, user_id, quiz_day)
        )
        """
    )
    return connection


def _today() -> str:
    return datetime.now(UTC).date().isoformat()


def _quiz_for_today(guild_id: int) -> dict:
    """Waehlt pro Server und Kalendertag immer dieselbe Frage aus."""
    return QUESTIONS[hash(f"{guild_id}:{_today()}") % len(QUESTIONS)]


def _claim_attempt(guild_id: int, user_id: int) -> bool:
    """Reserviert den heutigen Versuch und verhindert doppelte Button-Klicks."""
    try:
        with _connection() as connection:
            connection.execute(
                "INSERT INTO quiz_attempts (guild_id, user_id, quiz_day) VALUES (?, ?, ?)",
                (guild_id, user_id, _today()),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def _add_xp(guild_id: int, user_id: int, amount: int) -> None:
    # Nutzt dieselbe Datenbank wie tasks/xp.py, ohne dort interne Funktionen zu importieren.
    with _connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS user_xp (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                xp INTEGER NOT NULL DEFAULT 0,
                last_message_xp INTEGER NOT NULL DEFAULT 0,
                last_daily_claim INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (guild_id, user_id)
            )
            """
        )
        connection.execute(
            "INSERT OR IGNORE INTO user_xp (guild_id, user_id) VALUES (?, ?)",
            (guild_id, user_id),
        )
        connection.execute(
            "UPDATE user_xp SET xp = xp + ? WHERE guild_id = ? AND user_id = ?",
            (amount, guild_id, user_id),
        )


class QuizView(discord.ui.View):
    def __init__(self, quiz: dict):
        super().__init__(timeout=180)
        self.quiz = quiz
        for index, answer in enumerate(quiz["answers"]):
            button = discord.ui.Button(label=answer, style=discord.ButtonStyle.secondary)
            button.callback = self._answer_callback(index)
            self.add_item(button)

    def _answer_callback(self, selected: int):
        async def callback(interaction: discord.Interaction) -> None:
            if interaction.guild is None:
                return
            if not _claim_attempt(interaction.guild.id, interaction.user.id):
                await interaction.response.send_message(
                    "Du hast das heutige Quiz bereits beantwortet. Morgen gibt es die naechste Chance!",
                    ephemeral=True,
                )
                return

            if selected == self.quiz["correct"]:
                _add_xp(interaction.guild.id, interaction.user.id, QUIZ_XP)
                message = f"✅ Richtig! Du erhaeltst **{QUIZ_XP} XP**. {self.quiz['explanation']}"
            else:
                correct = self.quiz["answers"][self.quiz["correct"]]
                message = f"❌ Leider nicht. Richtig waere **{correct}** gewesen. {self.quiz['explanation']}"
            await interaction.response.send_message(message, ephemeral=True)

        return callback


async def send_tech_quiz(message: discord.Message) -> None:
    """Sendet eine Quizfrage; die Antwort wird pro Nutzer privat ausgewertet."""
    if message.guild is None:
        return
    quiz = _quiz_for_today(message.guild.id)
    embed = discord.Embed(
        title="🧠 Tech-Quiz des Tages",
        description=f"{quiz['question']}\n\nJede Person hat heute genau einen Versuch.",
        color=discord.Color.purple(),
    )
    embed.set_footer(text=f"Richtige Antwort: +{QUIZ_XP} XP")
    await message.channel.send(embed=embed, view=QuizView(quiz))
