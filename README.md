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

## Automatische Updates auf dem Raspberry Pi

Der Bot kann auf dem Raspberry Pi regelmäßig GitHub prüfen, Updates installieren und sich neu starten. Die mitgelieferten Dateien in `deploy/` werden einmalig installiert:

```bash
cd /home/pi/TechTalk_Bot_
sudo install -m 644 deploy/techtalk-bot.service /etc/systemd/system/techtalk-bot.service
sudo install -m 755 deploy/techtalk-bot-update.sh /usr/local/sbin/techtalk-bot-update
sudo install -m 644 deploy/techtalk-bot-update.service /etc/systemd/system/techtalk-bot-update.service
sudo install -m 644 deploy/techtalk-bot-update.timer /etc/systemd/system/techtalk-bot-update.timer
sudo systemctl daemon-reload
sudo systemctl enable --now techtalk-bot.service
sudo systemctl enable --now techtalk-bot-update.timer
```

Der Timer prüft zehn Minuten nach dem Booten und danach alle sechs Stunden. Bei einem neuen Commit auf `main` führt er sicher ein Fast-Forward-Update aus, installiert Abhängigkeiten und startet `techtalk-bot` neu. Lokale Änderungen auf dem Pi werden nicht überschrieben.

Die Dienste müssen zum verwendeten Pi-Nutzer passen. Bei einem anderen Nutzernamen als `pi` passe in diesen Dateien `BOT_USER` beziehungsweise `User` und die Pfade an:

```bash
sudo nano /usr/local/sbin/techtalk-bot-update
sudo nano /etc/systemd/system/techtalk-bot.service
```

Den Timer testen und Logs ansehen:

```bash
sudo systemctl start techtalk-bot-update.service
sudo systemctl status techtalk-bot-update.timer
journalctl -u techtalk-bot-update.service -n 50 --no-pager
```

## Sicherheit

Teile niemals die `.env`, Bot-Tokens oder Spotify-Client-Secrets. Diese Dateien und die lokale Datenbank sind bereits in `.gitignore` eingetragen.

## Start des Bots auf dem Raspberry Pi

```bash
cd ~/TechTalk_Bot_
source .venv/bin/activate
python -m pip install -r requirements.txt
python DiscordBot.py
```

### Als dauerhaften Systemdienst einrichten

Damit der Bot auch nach dem Schliessen des Terminals und nach einem Neustart des
Raspberry Pi weiterlaeuft, wird er einmalig als systemd-Dienst eingerichtet.
Die folgenden Schritte gelten fuer den Nutzer `pi5torben` und den Projektordner
`/home/pi5torben/TechTalk_Bot_`.

Falls die Datei `deploy/techtalk-bot.service` im Checkout vorhanden ist, kann
sie direkt installiert werden:

```bash
cd ~/TechTalk_Bot_
sudo install -m 644 deploy/techtalk-bot.service /etc/systemd/system/techtalk-bot.service
sudo sed -i 's|User=pi|User=pi5torben|; s|/home/pi/TechTalk_Bot_|/home/pi5torben/TechTalk_Bot_|g' /etc/systemd/system/techtalk-bot.service
```

Fehlt der Ordner `deploy/`, erstelle die Service-Datei manuell:

```bash
sudo nano /etc/systemd/system/techtalk-bot.service
```

Fuege diesen Inhalt ein und speichere in Nano mit `Ctrl + O`, `Enter`,
`Ctrl + X`:

```ini
[Unit]
Description=TechTalk Discord Bot
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=pi5torben
WorkingDirectory=/home/pi5torben/TechTalk_Bot_
EnvironmentFile=/home/pi5torben/TechTalk_Bot_/.env
ExecStart=/home/pi5torben/TechTalk_Bot_/.venv/bin/python /home/pi5torben/TechTalk_Bot_/DiscordBot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Danach den Dienst einlesen, aktivieren und starten:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now techtalk-bot.service
sudo systemctl status techtalk-bot.service --no-pager
```

Bei `active (running)` ist der Bot dauerhaft aktiv. Live-Logs lassen sich mit
folgendem Befehl ansehen:

```bash
journalctl -u techtalk-bot.service -f
```

## Änderungen zu GitHub übertragen

Führe diese Befehle auf deinem Entwicklungsrechner aus, nachdem du Änderungen am Projekt vorgenommen hast:

```bash
cd ~/TechTalk_Bot_
git status
git add <datei-oder-ordner>
git commit -m "Kurze Beschreibung der Änderung"
git push origin main
```

Beispiel, um die geänderte Bot-Datei und README zu übertragen:

```bash
git add DiscordBot.py README.md
git commit -m "Bot-Start und Dokumentation aktualisieren"
git push origin main
```

`git status` zeigt vor dem Commit, welche Dateien geändert sind. Nutze `git add .` nur, wenn du alle angezeigten Änderungen geprüft hast. Niemals `.env`, Bot-Tokens oder lokale Datenbanken committen.

Wenn GitHub zwischenzeitlich neue Änderungen enthält, aktualisiere zuerst deinen lokalen Stand:

```bash
git pull --rebase origin main
git push origin main
```

## Bot auf dem Raspberry Pi aktualisieren

Sobald Änderungen nach GitHub gepusht wurden, kannst du sie auf dem Raspberry Pi manuell übernehmen. Stoppe den Bot nur, wenn er direkt im Terminal läuft. Bei einem Systemd-Dienst übernimmt der letzte Befehl den Neustart.

```bash
cd ~/TechTalk_Bot_
git status
git pull --ff-only origin main
source .venv/bin/activate
python -m pip install -r requirements.txt
sudo systemctl restart techtalk-bot.service
sudo systemctl status techtalk-bot.service
```

`git pull --ff-only` lädt nur einen eindeutigen, sicheren GitHub-Stand und überschreibt keine lokalen Änderungen. Falls `git status` auf dem Pi Änderungen meldet, sichere oder committe diese zuerst; anschließend erneut aktualisieren.

### Automatische Updates aktivieren

Die mitgelieferten Systemd-Dateien können GitHub nach dem Booten und danach alle sechs Stunden prüfen. Für den Nutzer `pi5torben` müssen die Standardwerte `pi` einmal angepasst werden:

```bash
sudo sed -i 's/BOT_USER="pi"/BOT_USER="pi5torben"/' /usr/local/sbin/techtalk-bot-update
sudo sed -i 's|/home/pi/TechTalk_Bot_|/home/pi5torben/TechTalk_Bot_|g; s/User=pi/User=pi5torben/' /etc/systemd/system/techtalk-bot.service
sudo systemctl daemon-reload
sudo systemctl enable --now techtalk-bot.service
sudo systemctl enable --now techtalk-bot-update.timer
```

Die Aktualisierung sofort testen und die Ausgabe ansehen:

```bash
sudo systemctl start techtalk-bot-update.service
journalctl -u techtalk-bot-update.service -n 50 --no-pager
```

Nach jedem Push nach `main` übernimmt der Timer den neuen Stand beim nächsten Lauf und startet den Bot automatisch neu.
