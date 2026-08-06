import re
import time
from collections import defaultdict, deque
from datetime import timedelta

import discord

# Security-Konfiguration
LOG_CHANNEL_ID = 0  # Optional: ID eines Moderations-Log-Channels eintragen.
MAX_MESSAGES = 5
TIME_WINDOW = 8
DUPLICATE_LIMIT = 3
MENTION_LIMIT = 5
TIMEOUT_MINUTES = 1
BLOCK_INVITES = True
BLOCK_EVERYONE_HERE = True

INVITE_REGEX = re.compile(
    r"(?:https?://)?(?:www\.)?(?:discord\.gg|discord(?:app)?\.com/invite)/[A-Za-z0-9-]+",
    re.IGNORECASE,
)
SCAM_REGEX = re.compile(
    r"(?:free\s*(?:nitro|robux|steam)|discord\s*(?:nitro|gift)|"
    r"airdrop|crypto\s*giveaway|steamcommunity.*(?:login|gift))",
    re.IGNORECASE,
)

_message_history: dict[tuple[int, int], deque[float]] = defaultdict(deque)
_duplicate_history: dict[tuple[int, int, str], deque[float]] = defaultdict(deque)


def _is_exempt(member: discord.Member) -> bool:
    """Bots und Moderationsteam werden nicht automatisch moderiert."""
    return (
        member.bot
        or member.guild_permissions.administrator
        or member.guild_permissions.manage_messages
    )


async def _log(guild: discord.Guild, text: str) -> None:
    print(f"[SECURITY] {guild.name}: {text}")

    if not LOG_CHANNEL_ID:
        return

    channel = guild.get_channel(LOG_CHANNEL_ID)
    if isinstance(channel, discord.TextChannel):
        await channel.send(f"🛡️ **Security:** {text}")


async def _punish(message: discord.Message, reason: str) -> None:
    try:
        await message.delete()
    except (discord.Forbidden, discord.HTTPException):
        pass

    try:
        until = discord.utils.utcnow() + timedelta(minutes=TIMEOUT_MINUTES)
        await message.author.timeout(until, reason=reason)
        action = (
            f"{message.author.mention} wurde für {TIMEOUT_MINUTES} Minute(n) "
            "getimeoutet."
        )
    except (discord.Forbidden, discord.HTTPException):
        action = (
            f"{message.author.mention}: Nachricht gelöscht, Timeout nicht möglich. "
            "Prüfe Bot-Rolle und die Berechtigung ‚Mitglieder moderieren‘."
        )

    await _log(message.guild, f"{action}\nGrund: **{reason}**")


async def check_message_security(message: discord.Message) -> bool:
    """Prüft jede Servernachricht und gibt bei einer Blockierung True zurück."""
    if message.guild is None or not isinstance(message.author, discord.Member):
        return False

    if _is_exempt(message.author):
        return False

    content = message.content.strip()
    now = time.monotonic()

    if BLOCK_EVERYONE_HERE and (
        "@everyone" in content.lower() or "@here" in content.lower()
    ):
        await _punish(message, "Unerlaubte Massen-Erwähnung")
        return True

    mention_count = len(message.mentions) + len(message.role_mentions)
    if mention_count > MENTION_LIMIT:
        await _punish(message, f"Zu viele Erwähnungen ({mention_count})")
        return True

    if BLOCK_INVITES and INVITE_REGEX.search(content):
        await _punish(message, "Discord-Invite ist nicht erlaubt")
        return True

    if SCAM_REGEX.search(content):
        await _punish(message, "Möglicher Scam- oder Phishing-Inhalt")
        return True

    user_key = (message.guild.id, message.author.id)
    history = _message_history[user_key]
    history.append(now)
    while history and now - history[0] > TIME_WINDOW:
        history.popleft()

    if len(history) > MAX_MESSAGES:
        history.clear()
        await _punish(
            message,
            f"Mehr als {MAX_MESSAGES} Nachrichten in {TIME_WINDOW} Sekunden",
        )
        return True

    if content:
        duplicate_key = (message.guild.id, message.author.id, content.lower())
        duplicates = _duplicate_history[duplicate_key]
        duplicates.append(now)
        while duplicates and now - duplicates[0] > TIME_WINDOW:
            duplicates.popleft()

        if len(duplicates) >= DUPLICATE_LIMIT:
            duplicates.clear()
            await _punish(message, "Wiederholte identische Nachricht")
            return True

    return False
