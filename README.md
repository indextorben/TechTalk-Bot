# TechTalk Discord Bot

Ein Discord-Bot für die TechTalk-Community. Er begrüßt neue Mitglieder, verwaltet ein XP- und Rangsystem, ermöglicht Rollenbewerbungen und kann optional den aktuell gehörten Spotify-Titel anzeigen.

## Voraussetzungen

- Python 3.10 oder neuer
- Ein Discord-Bot mit aktiviertem **Message Content Intent** und **Server Members Intent** im [Discord Developer Portal](https://discord.com/developers/applications)
- Ein Bot-Token

Für die Spotify-Funktion wird zusätzlich eine Spotify-Developer-Anwendung benötigt.

## Installation

```powershell
git clone <repository-url>
Set-Location TechTalk_Bot_
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Lege im Projektordner eine Datei namens `.env` an. Mindestens der Discord-Token ist erforderlich:

```env
DISCORD_TOKEN=dein_discord_bot_token
```

## Starten

Im Windows-Terminal (PowerShell):

```powershell
Set-Location "C:\\Pfad\\zu\\TechTalk_Bot_"
& .\\.venv-windows\\Scripts\\python.exe DiscordBot.py
```

Für die einmalige Einrichtung unter Windows:

```powershell
$techTalkPython = Join-Path $env:LocalAppData "Programs\\Python\\Python314\\python.exe"
& $techTalkPython -m venv .venv-windows
& .\\.venv-windows\\Scripts\\python.exe -m pip install -r requirements.txt
```

Der direkte Startbefehl benötigt keine Aktivierung der virtuellen Umgebung. Der Ordner `.venv-windows` wird bewusst verwendet, falls eine vorhandene `.venv` auf einem anderen Betriebssystem angelegt wurde.

Beim ersten Start erzeugt der Bot bei Bedarf die lokale Datenbank `bot_data.sqlite3`. Sie enthält XP-Daten und – falls Spotify verwendet wird – OAuth-Zugangsdaten und sollte nicht ins Repository eingecheckt werden.

## Befehle

| Befehl | Funktion |
| --- | --- |
| `!help` | Zeigt die verfügbaren Befehle. |
| `!stats` | Zeigt die eigenen XP-Statistiken. |
| `!rank [@Nutzer]` | Zeigt den Rang eines Nutzers. |
| `!leaderboard` | Zeigt die XP-Bestenliste. |
| `!daily` | Holt den täglichen XP-Bonus ab. |
| `!delete` | Löscht eigene Nachrichten gemäß der Bot-Logik. |
| `!bewerben @Rolle Begründung` | Reicht eine Rollenbewerbung ein. |
| `!regeln` | Sendet die Regel-Akzeptanznachricht (nur Administratoren, im Regelkanal). |
| `!spotify link` | Sendet per Direktnachricht einen Spotify-Verbindungslink. |
| `!spotify` | Zeigt den aktuell gehörten Spotify-Titel. |

`!bewerben` ist für den Kanal `📌-rollen` vorgesehen; `!regeln` für `📜-regeln`. Im Kanal `start` vergibt der Bot keine XP.

## Spotify einrichten (optional)

1. Erstelle im [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) eine Anwendung.
2. Hinterlege dort dieselbe Callback-URL wie in `SPOTIFY_REDIRECT_URI`.
3. Ergänze die `.env`:

```env
SPOTIFY_CLIENT_ID=deine_client_id
SPOTIFY_CLIENT_SECRET=dein_client_secret
SPOTIFY_REDIRECT_URI=https://deine-domain.example/spotify/callback
SPOTIFY_WEB_HOST=0.0.0.0
SPOTIFY_WEB_PORT=8080
```

Die Callback-URL muss von Spotify erreichbar sein. Ohne diese Konfiguration startet der Bot weiterhin, die Spotify-Befehle bleiben jedoch deaktiviert.

## XP-Konfiguration (optional)

Diese Werte können in `.env` angepasst werden:

```env
XP_PER_MESSAGE=15
XP_MESSAGE_COOLDOWN=60
XP_DAILY_BONUS=100
XP_LEVEL_BASE=100
XP_LEVEL_EXPONENT=1.5
RANK_CHANNEL_ID=0
```

`RANK_CHANNEL_ID` ist die numerische Discord-Kanal-ID für Rangmeldungen. Der Wert `0` lässt die Funktion ohne festgelegten Rang-Kanal laufen.

## Sicherheit

Teile niemals die `.env`, Bot-Tokens oder Spotify-Client-Secrets. Diese Dateien und die lokale Datenbank sind bereits in `.gitignore` eingetragen.
