import discord

from tasks.xp import get_user_progress


def _progress_bar(progress: int, required: int, length: int = 12) -> str:
    """Erzeugt eine kompakte Fortschrittsanzeige fuer Discord."""
    filled = 0 if required <= 0 else round((progress / required) * length)
    filled = max(0, min(length, filled))
    return "█" * filled + "░" * (length - filled)


async def send_user_stats(
    message: discord.Message,
    member: discord.Member | None = None,
) -> None:
    user = member or message.author
    if message.guild is None or not isinstance(user, discord.Member):
        return

    level, total_xp, progress, required, rank = get_user_progress(
        message.guild.id, user.id
    )
    roles = [role.mention for role in user.roles if not role.is_default()]
    roles_text = ", ".join(roles[:8]) if roles else "Keine Rollen"
    if len(roles) > 8:
        roles_text += f" und {len(roles) - 8} weitere"

    embed = discord.Embed(
        title="Deine Server-Stats",
        description=(
            f"**Level {level}**  |  Server-Rang **#{rank}**\n"
            f"`{_progress_bar(progress, required)}`  **{progress:,} / {required:,} XP**"
        ).replace(",", "."),
        color=discord.Color.blurple(),
    )
    embed.set_author(name=user.display_name, icon_url=user.display_avatar.url)
    embed.set_thumbnail(url=user.display_avatar.url)
    embed.add_field(name="Level", value=f"**{level}**", inline=True)
    embed.add_field(name="Server-Rang", value=f"**#{rank}**", inline=True)
    embed.add_field(name="Gesamt-XP", value=f"**{total_xp:,}**".replace(",", "."), inline=True)
    embed.add_field(name="Rollen", value=roles_text, inline=False)
    embed.add_field(
        name="Dabei seit",
        value=discord.utils.format_dt(user.joined_at, style="D"),
        inline=True,
    )
    embed.add_field(
        name="Account erstellt",
        value=discord.utils.format_dt(user.created_at, style="D"),
        inline=True,
    )
    embed.set_footer(text=f"Nutzer-ID: {user.id}")

    await message.channel.send(embed=embed)
