from pathlib import Path
import sqlite3

import discord

DATABASEPATH = Path(__file__).resolve().parent.parent / "bot_data.sqlite3"

THEMES = {
    "blurple": 0x5865F2, 
    "grün": 0x57F287,
    "rot": 0xED4245,
    "gold": 0xFEE75C,
    "lila": 0x9B59B6,
}

def connection(): 
    db = sqlite3.connect(DATABASEPATH)
    db.row_factory = sqlite3.Row

    db.execute("""
        CREATE TABLE IF NOT EXISTS member_styles (
            guild_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            color INTEGER NOT NULL DEFAULT 5793266,
            emoji TEXT NOT NULL DEFAULT '✨',
            message_template TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (guild_id, user_id)
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS member_variables (
            guild_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            value TEXT NOT NULL,
            PRIMARY KEY (guild_id, user_id, name)
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS member_commands (
            guild_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            response TEXT NOT NULL,
            PRIMARY KEY (guild_id, user_id, name)
        )
    """)

    return db

def get_style(guild_id: int, user_id: int):
    with connection() as db:
        db.execute(
            "INSERT OR IGNORE INTO member_styles (guild_id, user_id) VALUES (?, ?)",
            (guild_id, user_id),
        )
        return db.execute(
            "SELECT * FROM member_styles WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()

def apply_member_style(embed: discord.Embed, member: discord.Member):
    """Aufruf vorhandene Bot-Embeds anwenden."""
    style = get_style(member.guild.id, member.id)
    embed.color = discord.Color(style["color"])
    embed.set_footer(text=f'{style["emoji"]} Persönliches Bot-Theme von {member.display_name}')
    return embed

def render_template(member: discord.Member, text: str) -> str: 
    with connection() as db: 
        variables = db.execute(
            """
            SELECT name, value FROM member_variables 
            WHERE guild_id = ? AND user_id = ? 
            """, 
            (member.guild.id, member.id),
        ).fetchall()

    values = {
        "name": member.display_name,
        "mention": member.mention,
        "server": member.guild.name, 
    }
    values.update({item["name"]: item["value"] for item in variables})

    for key, value in values.items(): 
        text = text.replace("{" + key + "}", value)

    return text 

async def handle_style_command(message: discord.Message) -> bool: 
    """
    Verarbeitet:
    !theme lila
    !farbe #ff8800
    !emoji 🚀
    !variable github https://github.com/name
    !befehl portfolio Mein Portfolio: {github}
    !meinbefehl portfolio
    """
    if message.guild is None or not isinstance(message.author, discord.Member):
        return False 
    
    parts = message.content.split(maxsplit=2)
    command = parts[0].lower()

    if command == "!style":
        await send_style_menu(message)
        return True

    if command == "!theme": 
        if len(parts) < 2 or parts[1].lower() not in THEMES: 
            await message.channel.send(
                "Verfügbare Themes: " + ", ".join(f"`{theme}`" for theme in THEMES)
            ) 
            return True 
        
        with connection() as db: 
            db.execute(
                "UPDATE member_styles SET color = ? WHERE guild_id = ? AND user_id = ?",
                (THEMES[parts[1].lower()], message.guild.id, message.author.id),
            )
        
        await message.channel.send(f"✅ Theme auf **{parts[1]}** gesetzt.")
        return True
    
    if command == "!farbe":
        if len(parts) < 2: 
            await message.channel.send("Format: `!farbe #ff8800`")
            return True

        try: 
            color = int(parts[1].replace("#", ""), 16)
            if not 0 <= color <= 0xFFFFFF:
                raise ValueError
        except ValueError:
            await message.channel.send("Bitte nutze eine gültige Farbe, z.B. `#ff8800`.")
            return True 
        
        with connection() as db: 
            db.execute(
                "UPDATE member_styles SET color = ? WHERE guild_id = ? AND user_id = ?",
                (color, message.guild.id, message.author.id), 
            )
        
        await message.channel.send("✅ Eigene Farbe gespeichert.")
        return True 
    
    if command == "!emoji": 
        if len(parts) < 2:
            await message.channel.send("Format: `!emoji 🚀`")
            return True 
        
        with connection() as db: 
            db.execute(
                "UPDATE member_styles SET emoji = ? WHERE guild_id = ? AND user_id = ?",
                (parts[1], message.guild.id, message.author.id),
            )

        await message.channel.send("✅ Eigenes Emoji gespeichert.")
        return True 

    if command == "!variable":
        if len(parts) < 3: 
            await message.channel.send("Format: `!variable name Wert`")
            return True
        
        with connection() as db:
            db.execute(
                """
                INSERT INTO member_variables (guild_id, user_id, name, value)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(guild_id, user_id, name)
                DO UPDATE SET value = excluded.value
                """,
                (message.guild.id, message.author.id, parts[1].lower(), parts[2]),
            )
        await message.channel.send(f"✅ Variable `{parts[1]}` gespeichert.")
        return True
    
    if command == "!befehl": 
        if len(parts) < 3: 
            await message.channel.send(
                "Format: `!befehl name Deine Nachricht mit {variablen}`"
            )
            return True 
        
        with connection() as db: 
            db.execute(
                """
                INSERT INTO member_commands (guild_id, user_id, name, response)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(guild_id, user_id, name)
                DO UPDATE SET response = excluded.response
                """,
                (
                    message.guild.id,
                    message.author.id,
                    parts[1].lower(),
                    parts[2],
                ),
            )

        await message.channel.send(f"✅ Eigener Befehl `!meinbefehl {parts[1]}` erstellt.")
        return True

    if command == "!meinbefehl": 
        if len(parts) < 2: 
            await message.channel.send("Format: `!meinbefehl name`")
            return True
        with connection() as db:
            result = db.execute(
                """
                SELECT response FROM member_commands
                WHERE guild_id = ? AND user_id = ? AND name = ?
                """,
                (message.guild.id, message.author.id, parts[1].lower()),
            ).fetchone()

        if result is None:
            await message.channel.send("Diesen eigenen Befehl gibt es nicht.")
            return True

        await message.channel.send(render_template(message.author, result["response"]))
        return True

    return False


class StyleSelect(discord.ui.Select):
    def __init__(self, owner_id: int):
        super().__init__(
            placeholder="Was möchtest du anpassen? …",
            options=[
                discord.SelectOption(label="Theme", emoji="🎨", value="theme"),
                discord.SelectOption(label="Eigene Farbe", emoji="🖌️", value="color"),
                discord.SelectOption(label="Eigenes Emoji", emoji="✨", value="emoji"),
            ],
        )
        self.owner_id = owner_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Dieses Menü gehört nicht dir.", ephemeral=True)
            return
        if self.values[0] == "theme":
            await interaction.response.edit_message(
                content="Wähle dein Theme:", view=ThemeView(self.owner_id)
            )
            return
        await interaction.response.send_modal(StyleValueModal(self.values[0]))


class ThemeSelect(discord.ui.Select):
    def __init__(self):
        super().__init__(
            placeholder="Theme auswählen …",
            options=[discord.SelectOption(label=name.title(), value=name) for name in THEMES],
        )

    async def callback(self, interaction: discord.Interaction):
        with connection() as db:
            db.execute(
                "UPDATE member_styles SET color = ? WHERE guild_id = ? AND user_id = ?",
                (THEMES[self.values[0]], interaction.guild.id, interaction.user.id),
            )
        await interaction.response.edit_message(
            content=f"✅ Theme **{self.values[0].title()}** gespeichert.", view=None
        )


class ThemeView(discord.ui.View):
    def __init__(self, owner_id: int):
        super().__init__(timeout=180)
        self.owner_id = owner_id
        self.add_item(ThemeSelect())

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.owner_id:
            return True
        await interaction.response.send_message("Dieses Menü gehört nicht dir.", ephemeral=True)
        return False


class StyleValueModal(discord.ui.Modal):
    def __init__(self, kind: str):
        super().__init__(title="Eigene Farbe" if kind == "color" else "Eigenes Emoji")
        self.kind = kind
        self.value_input = discord.ui.TextInput(
            label="Hex-Farbe" if kind == "color" else "Emoji",
            placeholder="#ff8800" if kind == "color" else "🚀",
            max_length=7 if kind == "color" else 50,
        )
        self.add_item(self.value_input)

    async def on_submit(self, interaction: discord.Interaction):
        value = self.value_input.value.strip()
        if self.kind == "color":
            try:
                value = int(value.replace("#", ""), 16)
                if not 0 <= value <= 0xFFFFFF:
                    raise ValueError
            except ValueError:
                await interaction.response.send_message("Nutze eine Farbe wie `#ff8800`.", ephemeral=True)
                return
            column = "color"
        else:
            column = "emoji"
        with connection() as db:
            db.execute(
                f"UPDATE member_styles SET {column} = ? WHERE guild_id = ? AND user_id = ?",
                (value, interaction.guild.id, interaction.user.id),
            )
        await interaction.response.send_message("✅ Gespeichert.", ephemeral=True)


class StyleMenuView(discord.ui.View):
    def __init__(self, owner_id: int):
        super().__init__(timeout=180)
        self.add_item(StyleSelect(owner_id))


async def send_style_menu(message: discord.Message):
    await message.channel.send(
        f"{message.author.mention}, passe dein Bot-Profil an:",
        view=StyleMenuView(message.author.id),
    )
