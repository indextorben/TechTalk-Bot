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

    if command == "!theme": 
        if len(parts) < 2 or parts[1].lower() not in THEMES: 
            await message.channel.send(
                "Verfügbare Themes: " + ", ".join(f"`{theme}`" for theme in THEMES)
            ) 
            return True 
        
        with connection() as db: 
            db.execute(
                "UPDATE member_styles SET color = ? WHERE guild_id = ? AND user_id = ?",
                (THEMES[parts[1].lower()], messag.guild.id, message.author.id),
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