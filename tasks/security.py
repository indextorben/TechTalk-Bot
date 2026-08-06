import re 
import time 
from collections import defaultdict, deque

import discord
from discord.ext import commands 

# =========================
# Konfiguration 
# =========================

LOG_CHANNEL_ID = 0 # ID des Moderation-Log-Channels eintragen, sonst 0 

MAX_MESSAGES = 5                # Max Nachrichten
TIME_WINDOW = 8                 # ... innerhalb dieser Sekunden 
DUPLICATE_LIMIT = 3             # Gleiche Nachricht so oft erlaubt 
MENTION_LIMIT = 5               # Max. User-/Rollen-Erwähnung 
TIMEOUT_MINUTES = 1             # Timeout bei Spam
BLOCK_INVITES = True            # Discord-Invites blockieren 
BLOCK_EVERYONE_HERE = True      # @everyone / @here blockieren

ALLOWED_INVITE_GUILDS = set() # Optional: erlaubte Server-IDs 

INVITE_REGEX = re.compile(
    r"(?:https?://)?(?:www\.)?(?:discord\.gg|discord(?:app)?\.com/invite)/[A-Za-z0-9-]+",
    re.IGNORECASE,
)

SUSPICIOUS_LINK_REGEX = re.compile(
    r"(?:free\s*(?:nitro|robux|steam)|"
    r"discord\s*(?:nitro|gift)|"
    r"airdrop|crypto\s*giveaway|"
    r"steamcommunity.*(?:login|gift))",
    re.IGNORECASE,
)

class Security(commands.Cog): 
    def __init__(self, bot: commands.Bot): 
        self.bot = bot
        self.messages = defaultdict(deque)
        self.duplicates = defaultdict(deque)
    
    def is_exempt(self, member: discord.Member) -> bool: 
        """Admins, Moderatoren und Bots werden nicht automatisch bestraft."""
        return ( 
            or member.guild_permissions.manage_messages
            or member.guild_permissions.administrator
        )

    async def log(self, guild: discord.Guild, text: str): 
        print(f"[SECURITY] {guild.name}: {text}")

        if not LOG_CHANNEL_ID:
            return
        
        channel = guild.get_channel(LOG_CHANNEL_ID)
        if isinstance(channel, discord.TextChannel):
            embed = discord.Embed(
                title="🛡️ Security-Log",
                description=text,
                color=discord.Color.red(),
                timestamp=discord.utils.utcnow(),
            )
            await channel.send(embed=embed)

    async def punish(
        self,
        message: discord.Message, 
        reason: str, 
        delete_message: bool = True, 
    ): 

        member = message.author
        guild = message.guild
        
        if delete_message:
            try: 
                await message.delete()
            except discord.HTTPException: 
                pass

        try: 
            until = discord.utils.utcnow() + discord.utils.compute_timedelta(
                minutes = TIMEOUT_MINUTES
            )
            await member.timedout(until, reason=reason)
            action = f"{member.mention} wurde für {TIMEOUT_MINUTES} Minuten getimeoutet"
        except discord.Forbidden: 
            action = ( 
                f"{member.mention}: Nachricht gelöscht, aber Timeout nicht möglich "
                "(Bot-Rolle muss über der Nutzerrolle stehen und "
                "`Mitglieder moderieren` besitzen)."
            )

            await self.log(guild, f"{action}\n**Grund:** {reason}")

        @commands.Cog.listener()
        async def on_message(self, message: discord.Messages): 
            if not message.guild or not isinstance(message.author, discord.Member): 
                return 
            
            if self.is_exempt(message.author): 
                return
            
            member = message.author
            content = message.content.strip()
            now = time.monotonic()

            #1. @everyone / @here 
            if BLOCK_EVERYONE_HERE and (
                "@everyone" in content.lower() or "@here" in content.lower()
            ): 
                await self.punish(message, "Unerlaubte Massen-Erwähnung")
                return

            #2. zu viele Erwähnungen 
            mention_count = len(message.mentions) + len(message.role_mentions)
            if mention_count > MENTION_LIMIT: 
                await self.punish(
                    f"Zu viele Erwähnungen ({mention_count}/{MENTION_LIMIT})"
                )
                return
            
            #3. Discord-Invites 
            invite_match = INVITE_REGEX.search(content)
            if BLOCK_INVITES and invite_match: 
                await self.punish(message, "Discord-Invite ist nicht erlaubt")
                return 
            
            #4 Bekannte Scam-/Pishing-Begriffe 
            if SUSPICIOUS_LINK_REGEX.search(content):
                await self.punish(
                    message, 
                    "Möglicher Scam-/Pishing-Inhalt erkannt",
                )
                return
            
            #5. Nachrichten-Flood - kanalübergreifend 
            key = (message.guild.id, member.id)
            history = self.messages[key]
            history.append(now)

            while history and now - history[0] > TIME_WINDOW: 
                history.popleft()
            
            if len(history) > MAX_MESSAGES:
                history.clear()
                await self.punish(
                    message, 
                    f"Nachrichten Flood: mehr als {MAX_MESSAGES} Nachrichten in {TIME_WINDOW} Sekunden",
                )
                return
            
            #6. Wiederholte, identische Nachrichten 
            if content: 
                duplicate_key = (message.guild.id, member.id, content.lower())
                duplicate_history = self.duplicate[duplicate_key]
                duplicate_history.append(now),

                while duplicate_history and now - duplicate_history[0] > TIME_WINDOW:
                    duplicate_history.popleft()
                
                if len(duplicate_history) >= DUPLICATE_LIMIT:
                    duplicate_history.clear()
                    await self.punish(
                        message, 
                        f"Wiederholte identische Nachricht ({DUPLICATE_LIMIT}x)",
                    )

async def setup(bot: commands.Bot):
    await bot.add_cog(Security(bot))