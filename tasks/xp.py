"""Einfaches, persistentes Level-System fuer Discord.

Die Werte der XP-Kurve lassen sich ueber Umgebungsvariablen anpassen:
XP_LEVEL_BASE (Standard: 100) und XP_LEVEL_EXPONENT (Standard: 1.5).
"""

import os
import sqlite3
import time
from pathlib import Path

import discord


DATABASE_PATH = Path(__file__).resolve().parent.parent / "bot_data.sqlite3"
XP_PER_MESSAGE = int(os.getenv("XP_PER_MESSAGE", "15"))
MESSAGE_COOLDOWN_SECONDS = int(os.getenv("XP_MESSAGE_COOLDOWN", "60"))
DAILY_XP = int(os.getenv("XP_DAILY_BONUS", "100"))
DAILY_COOLDOWN_SECONDS = 24 * 60 * 60
XP_LEVEL_BASE = int(os.getenv("XP_LEVEL_BASE", "100"))
XP_LEVEL_EXPONENT = float(os.getenv("XP_LEVEL_EXPONENT", "1.5"))
RANK_CHANNEL_ID = int(os.getenv("RANK_CHANNEL_ID", "0"))  # Standardwert 0, wenn nicht gesetzt

def _connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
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
    return connection


def xp_for_level(level: int) -> int:
    """Gesamt-XP, die zum Erreichen eines Levels erforderlich sind."""
    if level <= 1:
        return 0
    return int(XP_LEVEL_BASE * (level - 1) ** XP_LEVEL_EXPONENT)


def level_for_xp(xp: int) -> int:
    level = 1
    while xp_for_level(level + 1) <= xp:
        level += 1
    return level


def _get_or_create(connection: sqlite3.Connection, guild_id: int, user_id: int) -> sqlite3.Row:
    connection.execute(
        "INSERT OR IGNORE INTO user_xp (guild_id, user_id) VALUES (?, ?)",
        (guild_id, user_id),
    )
    return connection.execute(
        "SELECT * FROM user_xp WHERE guild_id = ? AND user_id = ?",
        (guild_id, user_id),
    ).fetchone()


def get_user_progress(guild_id: int, user_id: int) -> tuple[int, int, int, int, int]:
    """Liefert XP, Level, Fortschritt, XP bis zum naechsten Level und Server-Rang."""
    with _connection() as connection:
        user = _get_or_create(connection, guild_id, user_id)
        xp = user["xp"]
        rank = connection.execute(
            "SELECT COUNT(*) + 1 FROM user_xp WHERE guild_id = ? AND xp > ?",
            (guild_id, xp),
        ).fetchone()[0]

    level = level_for_xp(xp)
    current_level_xp = xp_for_level(level)
    next_level_xp = xp_for_level(level + 1)
    return level, xp, xp - current_level_xp, next_level_xp - current_level_xp, rank


async def _announce_level_up(
    guild: discord.Guild,
    member: discord.Member,
    old_level: int,
    new_level: int,
    total_xp: int,
) -> None:
    """Veroeffentlicht Rangaufstiege im konfigurierten Rang-Channel."""
    rank_channel = guild.get_channel(RANK_CHANNEL_ID)
    if rank_channel is None or not hasattr(rank_channel, "send"):
        return

    embed = discord.Embed(
        title="Rangaufstieg!",
        description=f"Glückwunsch {member.mention}! Du hast einen neuen Rang erreicht.",
        color=discord.Color.gold(),
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="Neuer Rang", value=f"**Level {new_level}**", inline=True)
    embed.add_field(name="Aufstieg", value=f"Level {old_level} -> **{new_level}**", inline=True)
    embed.add_field(
        name="Gesammelte XP",
        value=f"**{total_xp:,} XP**".replace(",", "."),
        inline=True,
    )
    embed.set_footer(text="Weiter so - **Level {new_level}** wartet schon!")

    await rank_channel.send(content=member.mention, embed=embed)


async def award_message_xp(message: discord.Message) -> None:
    """Vergibt XP fuer normale Nachrichten, maximal einmal je Cooldown."""
    if message.guild is None or message.author.bot or message.content.startswith("!"):
        return

    now = int(time.time())
    with _connection() as connection:
        user = _get_or_create(connection, message.guild.id, message.author.id)
        if now - user["last_message_xp"] < MESSAGE_COOLDOWN_SECONDS:
            return

        old_level = level_for_xp(user["xp"])
        new_xp = user["xp"] + XP_PER_MESSAGE
        new_level = level_for_xp(new_xp)
        connection.execute(
            "UPDATE user_xp SET xp = ?, last_message_xp = ? WHERE guild_id = ? AND user_id = ?",
            (new_xp, now, message.guild.id, message.author.id),
        )

    if new_level > old_level:
        await _announce_level_up(
            message.guild, message.author, old_level, new_level, new_xp
        )


async def send_rank(message: discord.Message, member: discord.Member | None = None) -> None:
    if message.guild is None:
        return
    member = member or message.author
    with _connection() as connection:
        user = _get_or_create(connection, message.guild.id, member.id)
        rank = connection.execute(
            "SELECT COUNT(*) + 1 FROM user_xp WHERE guild_id = ? AND xp > ?",
            (message.guild.id, user["xp"]),
        ).fetchone()[0]

    level = level_for_xp(user["xp"])
    current_floor = xp_for_level(level)
    next_level_xp = xp_for_level(level + 1)
    progress = user["xp"] - current_floor
    required = next_level_xp - current_floor
    embed = discord.Embed(title=f"Level von {member.display_name}", color=discord.Color.blurple())
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="Level", value=str(level), inline=True)
    embed.add_field(name="XP", value=f"{progress} / {required}", inline=True)
    embed.add_field(name="Server-Rang", value=f"#{rank}", inline=True)
    await message.channel.send(embed=embed)


async def send_leaderboard(message: discord.Message) -> None:
    if message.guild is None:
        return
    with _connection() as connection:
        entries = connection.execute(
            "SELECT user_id, xp FROM user_xp WHERE guild_id = ? ORDER BY xp DESC LIMIT 10",
            (message.guild.id,),
        ).fetchall()

    if not entries:
        await message.channel.send("Noch hat niemand XP gesammelt.")
        return

    lines = []
    for place, entry in enumerate(entries, start=1):
        member = message.guild.get_member(entry["user_id"])
        name = member.display_name if member else f"Unbekannter Nutzer ({entry['user_id']})"
        lines.append(f"**{place}.** {name} — Level {level_for_xp(entry['xp'])} · {entry['xp']} XP")
    embed = discord.Embed(title="🏆 XP-Leaderboard", description="\n".join(lines), color=discord.Color.gold())
    await message.channel.send(embed=embed)


async def claim_daily_bonus(message: discord.Message) -> None:
    if message.guild is None:
        return
    now = int(time.time())
    with _connection() as connection:
        user = _get_or_create(connection, message.guild.id, message.author.id)
        remaining = DAILY_COOLDOWN_SECONDS - (now - user["last_daily_claim"])
        if remaining > 0:
            hours, remainder = divmod(remaining, 3600)
            minutes = remainder // 60
            await message.channel.send(f"{message.author.mention}, dein Tagesbonus ist in {hours} Std. {minutes} Min. wieder verfügbar.")
            return
        old_level = level_for_xp(user["xp"])
        new_xp = user["xp"] + DAILY_XP
        new_level = level_for_xp(new_xp)
        connection.execute(
            "UPDATE user_xp SET xp = ?, last_daily_claim = ? WHERE guild_id = ? AND user_id = ?",
            (new_xp, now, message.guild.id, message.author.id),
        )
    await message.channel.send(f"🎁 {message.author.mention}, du hast deinen Tagesbonus von **{DAILY_XP} XP** erhalten!")
    if new_level > old_level:
        await _announce_level_up(
            message.guild, message.author, old_level, new_level, new_xp
        )
