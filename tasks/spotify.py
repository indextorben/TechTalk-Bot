"""Spotify-Verknuepfung fuer Discord-Nutzer."""

import os
import secrets
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlencode, urlparse

import aiohttp
from aiohttp import web


DATABASE_PATH = Path(__file__).resolve().parent.parent / "bot_data.sqlite3"
CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")
REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI")
WEB_HOST = os.getenv("SPOTIFY_WEB_HOST", "0.0.0.0")
WEB_PORT = int(os.getenv("SPOTIFY_WEB_PORT", "8080"))

AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
CURRENT_TRACK_URL = "https://api.spotify.com/v1/me/player/currently-playing?additional_types=track"


class SpotifyService:
    def __init__(self) -> None:
        self.runner: web.AppRunner | None = None

    @property
    def configured(self) -> bool:
        return bool(CLIENT_ID and CLIENT_SECRET and REDIRECT_URI)

    def _connection(self) -> sqlite3.Connection:
        connection = sqlite3.connect(DATABASE_PATH)
        connection.row_factory = sqlite3.Row
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS spotify_accounts (
                discord_user_id INTEGER PRIMARY KEY,
                access_token TEXT NOT NULL,
                refresh_token TEXT NOT NULL,
                expires_at INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS spotify_link_states (
                state TEXT PRIMARY KEY,
                discord_user_id INTEGER NOT NULL,
                expires_at INTEGER NOT NULL
            )
            """
        )
        return connection

    async def start_web_server(self) -> None:
        """Startet den OAuth-Callback-Endpunkt einmal beim Bot-Start."""
        if not self.configured:
            print("Spotify ist nicht konfiguriert; Spotify-Befehle sind deaktiviert.")
            return
        if self.runner is not None:
            return

        callback_path = urlparse(REDIRECT_URI).path
        if not callback_path:
            raise RuntimeError("SPOTIFY_REDIRECT_URI muss einen Callback-Pfad enthalten.")

        app = web.Application()
        app.router.add_get(callback_path, self.spotify_callback)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        await web.TCPSite(self.runner, WEB_HOST, WEB_PORT).start()
        print(f"Spotify-Callback läuft auf Port {WEB_PORT}.")

    def create_link_url(self, discord_user_id: int) -> str | None:
        """Erstellt einen zehn Minuten gültigen OAuth-Link für einen Discord-Nutzer."""
        if not self.configured:
            return None

        state = secrets.token_urlsafe(32)
        now = int(time.time())
        with self._connection() as connection:
            connection.execute("DELETE FROM spotify_link_states WHERE expires_at < ?", (now,))
            connection.execute(
                "INSERT INTO spotify_link_states (state, discord_user_id, expires_at) VALUES (?, ?, ?)",
                (state, discord_user_id, now + 600),
            )

        query = urlencode(
            {
                "client_id": CLIENT_ID,
                "response_type": "code",
                "redirect_uri": REDIRECT_URI,
                "scope": "user-read-currently-playing",
                "state": state,
                "show_dialog": "true",
            }
        )
        return f"{AUTHORIZE_URL}?{query}"

    async def spotify_callback(self, request: web.Request) -> web.Response:
        code = request.query.get("code")
        state = request.query.get("state")
        if request.query.get("error"):
            return web.Response(text="Spotify-Verbindung wurde abgebrochen.", content_type="text/html")
        if not code or not state:
            return web.Response(text="Ungültige Spotify-Anfrage.", status=400)

        now = int(time.time())
        with self._connection() as connection:
            row = connection.execute(
                "SELECT discord_user_id FROM spotify_link_states WHERE state = ? AND expires_at >= ?",
                (state, now),
            ).fetchone()
            connection.execute("DELETE FROM spotify_link_states WHERE state = ?", (state,))

        if row is None:
            return web.Response(text="Der Verbindungslink ist ungültig oder abgelaufen.", status=400)

        token_data = await self._exchange_code(code)
        if token_data is None or "refresh_token" not in token_data:
            return web.Response(text="Spotify-Token konnte nicht abgerufen werden.", status=500)

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO spotify_accounts (discord_user_id, access_token, refresh_token, expires_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(discord_user_id) DO UPDATE SET
                    access_token = excluded.access_token,
                    refresh_token = excluded.refresh_token,
                    expires_at = excluded.expires_at
                """,
                (
                    row["discord_user_id"],
                    token_data["access_token"],
                    token_data["refresh_token"],
                    now + token_data["expires_in"] - 60,
                ),
            )
        return web.Response(
            text="<h2>Spotify wurde erfolgreich verbunden.</h2><p>Du kannst dieses Fenster schließen.</p>",
            content_type="text/html",
        )

    async def _exchange_code(self, code: str) -> dict | None:
        data = {"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT_URI}
        auth = aiohttp.BasicAuth(CLIENT_ID, CLIENT_SECRET)
        async with aiohttp.ClientSession() as session:
            async with session.post(TOKEN_URL, data=data, auth=auth) as response:
                return await response.json() if response.status == 200 else None

    async def _refresh_token(self, discord_user_id: int, refresh_token: str) -> str | None:
        data = {"grant_type": "refresh_token", "refresh_token": refresh_token}
        auth = aiohttp.BasicAuth(CLIENT_ID, CLIENT_SECRET)
        async with aiohttp.ClientSession() as session:
            async with session.post(TOKEN_URL, data=data, auth=auth) as response:
                if response.status != 200:
                    return None
                token_data = await response.json()

        new_refresh_token = token_data.get("refresh_token", refresh_token)
        with self._connection() as connection:
            connection.execute(
                "UPDATE spotify_accounts SET access_token = ?, refresh_token = ?, expires_at = ? WHERE discord_user_id = ?",
                (
                    token_data["access_token"],
                    new_refresh_token,
                    int(time.time()) + token_data["expires_in"] - 60,
                    discord_user_id,
                ),
            )
        return token_data["access_token"]

    async def current_track(self, discord_user_id: int) -> tuple[str, dict | None]:
        if not self.configured:
            return "not_configured", None

        with self._connection() as connection:
            account = connection.execute(
                "SELECT access_token, refresh_token, expires_at FROM spotify_accounts WHERE discord_user_id = ?",
                (discord_user_id,),
            ).fetchone()
        if account is None:
            return "not_linked", None

        access_token = account["access_token"]
        if account["expires_at"] <= int(time.time()):
            access_token = await self._refresh_token(discord_user_id, account["refresh_token"])
            if access_token is None:
                return "error", None

        headers = {"Authorization": f"Bearer {access_token}"}
        async with aiohttp.ClientSession() as session:
            async with session.get(CURRENT_TRACK_URL, headers=headers) as response:
                if response.status == 204:
                    return "nothing_playing", None
                if response.status != 200:
                    return "error", None
                payload = await response.json()

        item = payload.get("item")
        if not item:
            return "nothing_playing", None
        return "ok", {
            "title": item["name"],
            "artists": ", ".join(artist["name"] for artist in item["artists"]),
            "url": item["external_urls"]["spotify"],
            "album": item["album"]["name"],
            "cover_url": item["album"]["images"][0]["url"] if item["album"]["images"] else None,
        }


spotify = SpotifyService()
