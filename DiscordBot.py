import os

import certifi
from dotenv import load_dotenv

os.environ["SSL_CERT_FILE"] = certifi.where()
load_dotenv()

import discord

from tasks.stats import send_user_stats
from tasks.welcome import welcome_user
from tasks.delete_user_messages import send_delete_menu
from tasks.spotify import spotify
from tasks.xp import award_message_xp, claim_daily_bonus, send_leaderboard, send_rank
from tasks.tech_quiz import send_tech_quiz
from tasks.rules import RULES_CHANNEL_NAME, RulesAcceptanceView
from tasks.update_checker import update_checker
from tasks.poll import create_poll
from tasks.security import check_message_security
from tasks.message_guard import claim_message
from tasks.style import handle_style_command
from tasks.command_menus import (
    send_poll_menu,
    send_quiz_menu,
    send_rank_menu,
    send_stats_menu,
)
from tasks.role import remove_role_from_member, send_role_application
from tasks.onboarding import (
    ChannelRoleView,
    configured_channel_roles,
    send_onboarding_prompt,
)

class MyDiscordBot(discord.Client):
    async def on_ready(self):
        print("Bot is ready and connected to TechTalk!")
        self.add_view(RulesAcceptanceView())
        if configured_channel_roles():
            self.add_view(ChannelRoleView())

        if not getattr(self, "spotify_started", False):
            await spotify.start_web_server()
            self.spotify_started = True

        update_checker.start(self)

    async def on_member_join(self, member):
        # Neue Mitglieder dürfen zunächst nur die Willkommens-Kategorie sehen.
        # Sobald sie später eine passende Serverrolle erhalten, kann diese ihnen
        # zusätzliche Channels freischalten.
        welcome_category_name = "Willkommen 🎉"
        welcome_category = discord.utils.get(
            member.guild.categories, name=welcome_category_name
        )

        if welcome_category is None:
            print(f"Kategorie '{welcome_category_name}' wurde nicht gefunden.")
            return

        hidden_permissions = discord.PermissionOverwrite(view_channel=False)
        visible_permissions = discord.PermissionOverwrite(
            view_channel=True,
            read_message_history=True,
            send_messages=True,
        )

        # Alle Kategorien und ihre Channels ausblenden – außer Willkommen 🎉.
        for category in member.guild.categories:
            permissions = visible_permissions if category == welcome_category else hidden_permissions
            await category.set_permissions(member, overwrite=permissions)

        # Auch nicht synchronisierte Channel-Berechtigungen überschreiben, damit
        # kein Channel außerhalb von Willkommen 🎉 versehentlich sichtbar bleibt.
        for channel in member.guild.channels:
            if isinstance(channel, discord.CategoryChannel):
                continue

            permissions = (
                visible_permissions
                if channel.category == welcome_category
                else hidden_permissions
            )
            await channel.set_permissions(member, overwrite=permissions)

        await welcome_user(member)

    async def on_message(self, message):
        #Verhindere, dass der Bot auf seine eigenen Nachrichten reagiert
        if message.author == self.user:
            return 

        # Verhindert doppelte Antworten und doppelte XP bei versehentlichen Doppelstarts.
        if not claim_message(message.id):
            return

        if await check_message_security(message):
                return
        
        # !rank soll in jedem erlaubten Server-Channel funktionieren.
        if message.content.strip() == "!rank":
            await send_rank_menu(message)
            return

        if message.content == "!spotify link":
            link_url = spotify.create_link_url(message.author.id)
            if link_url is None:
                await message.channel.send("Spotify ist noch nicht konfiguriert.")
                return
            try:
                await message.author.send(
                    "Verbinde dein Spotify-Konto über diesen einmal gültigen Link:\n"
                    f"{link_url}"
                )
                await message.channel.send(f"{message.author.mention}, ich habe dir einen privaten Verbindungslink gesendet.")
            except discord.Forbidden:
                await message.channel.send(f"{message.author.mention}, aktiviere bitte Direktnachrichten für diesen Server.")
            return

        if message.content == "!spotify":
            status, track = await spotify.current_track(message.author.id)
            if status == "not_linked":
                await message.channel.send(f"{message.author.mention}, verbinde zuerst dein Konto mit `!spotify link`.")
            elif status == "nothing_playing":
                await message.channel.send(f"{message.author.mention}, du hörst gerade nichts auf Spotify.")
            elif status == "error":
                await message.channel.send("Spotify konnte gerade nicht abgefragt werden. Bitte verbinde dein Konto bei Bedarf erneut.")
            else:
                embed = discord.Embed(
                    title="🎵 Läuft gerade auf Spotify",
                    description=f"[{track['title']}]({track['url']})",
                    color=discord.Color.green(),
                )
                embed.add_field(name="Interpret", value=track["artists"], inline=False)
                embed.add_field(name="Album", value=track["album"], inline=False)
                if track["cover_url"]:
                    embed.set_thumbnail(url=track["cover_url"])
                await message.channel.send(embed=embed)
            return

        if message.content.strip() == "!bewerben":
            await send_role_application(message)
            return

        if message.content.strip() == "!entziehen":
            await remove_role_from_member(message)
            return

        if await send_onboarding_prompt(message):
            return

        # Im Start-Channel gibt es keine XP; die Befehle oben funktionieren trotzdem.
        if getattr(message.channel, "name", None) == "start":
            return

        #Bei !help Befehl, sende eine Hilfsnachricht
        if message.content.startswith("!help"):
            await message.channel.send(
                "**Verfügbare Befehle:**\n"
                "`!stats` – deine Statistiken\n"
                "`!rank [@Nutzer]` – Rang eines Mitglieds\n"
                "`!leaderboard` – Rangliste\n"
                "`!daily` – täglichen Bonus abholen\n"
                "`!quiz` – Tech-Quiz starten\n"
                "`!spotify` / `!spotify link` – Spotify anzeigen oder verbinden\n"
                "`!bewerben` – Rollenbewerbung starten\n"
                "`!delete @Nutzer [Anzahl]` / `!delete @all` – Nachrichten löschen (Team)\n"
                "`!entziehen` – Rolle entziehen (Team)\n"
                "`!poll` – Umfrage erstellen (Team)\n"
                "`!theme [Name]` – Bot-Theme wählen\n"
                "`!farbe [#hex]` – eigene Bot-Farbe setzen\n"
                "`!emoji [Emoji]` – persönliches Bot-Emoji setzen\n"
                "`!variable [Name] [Wert]` – eigene Variable speichern\n"
                "`!befehl [Name] [Text]` – eigenen Textbefehl erstellen\n"
                "`!meinbefehl [Name]` – eigenen Textbefehl ausführen\n"
                "`!regeln` – Regeln senden (Admin)"
            )
            return

        #bei !stats Befehl, sende die Benutzerstatistiken
        if message.content.strip() == "!stats":
            await send_stats_menu(message)
            return

        if message.content.strip() == "!delete":
            await send_delete_menu(message)
            return

        if message.content.startswith("!leaderboard"):
            await send_leaderboard(message)

        if message.content.startswith("!daily"):
            await claim_daily_bonus(message)

        if message.content.strip() == "!quiz":
            await send_quiz_menu(message)
            return

        if message.content.strip() == "!poll":
            await send_poll_menu(message)
            return

        if message.content.startswith("!"):
            await message.channel.send(
                "Diesen Befehl kenne ich nicht.\n\n"
                "**Verfügbare Befehle:**\n"
                "`!help` – zeigt diese Übersicht\n"
                "`!stats` – deine Statistiken\n"
                "`!rank [@Nutzer]` – Rang eines Mitglieds\n"
                "`!leaderboard` – Rangliste\n"
                "`!daily` – täglichen Bonus abholen\n"
                "`!quiz` – Tech-Quiz starten\n"
                "`!spotify` / `!spotify link` – Spotify anzeigen oder verbinden\n"
                "`!bewerben` – Rollenbewerbung starten\n"
                "`!delete @Nutzer [Anzahl]` / `!delete @all` – Nachrichten löschen (Team)\n"
                "`!entziehen` – Rolle entziehen (Team)\n"
                "`!poll` – Umfrage erstellen (Team)\n"
                "`!theme [Name]` – Bot-Theme wählen\n"
                "`!farbe [#hex]` – eigene Bot-Farbe setzen\n"
                "`!emoji [Emoji]` – persönliches Bot-Emoji setzen\n"
                "`!variable [Name] [Wert]` – eigene Variable speichern\n"
                "`!befehl [Name] [Text]` – eigenen Textbefehl erstellen\n"
                "`!meinbefehl [Name]` – eigenen Textbefehl ausführen\n"
                "`!regeln` – Regeln senden (Admin)"
            )
            return

        await award_message_xp(message)

        if message.content == "!regeln": 
            if not message.author.guild_permissions.administrator:
                await message.channel.send("Dafür fehlen dir die Rechte.")
                return
            
            if message.channel.name != RULES_CHANNEL_NAME:
                await message.channel.send(
                    f"Nutze diesen Befehl bitte im Channel `{RULES_CHANNEL_NAME}´."
                )
                return 
            
            embed = discord.Embed(
                title="📜 Nutzungsbedingungen", 
                description=( 
                    "Lies bitte die Serverregeln und Nutzungsbedingungen sorgfältig.\n\n"
                    "Klicke anschließend auf **\"Nutzungsbedingungen akzeptieren\"**, "
                    "um die restlichen Bereiche des Servers freizuschalten."
                ), 
                color=discord.Color.green(),
            )

            await message.channel.send(embed=embed, view=RulesAcceptanceView())
            return

            if await handle_style_command(message):
                return


intents = discord.Intents.default() #Intents für den Bot erstellen
intents.message_content = True  #Intent für den Zugriff auf Nachrichteninhalte aktivieren
intents.members = True #Intent für den Zugriff auf Mitgliederinformationen aktivieren
discordBot = MyDiscordBot(intents=intents) #discordBot Instanz erstellen und Intents übergeben
token = os.getenv("DISCORD_TOKEN") #Token aus der .env Datei abrufen

#Fehlerausgabe, wenn der Token nicht gefunden wird
if not token:
    raise RuntimeError("DISCORD_TOKEN fehlt. Lege ihn in der .env Datei an.")

discordBot.run(token) #Bot starten und mit dem Discord Server verbinden
 
