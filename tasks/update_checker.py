"""Prueft periodisch, ob auf GitHub eine neuere Bot-Version bereitsteht."""

import asyncio
import os
from pathlib import Path

import discord


PROJECT_DIRECTORY = Path(__file__).resolve().parent.parent
UPDATE_CHANNEL_ID = int(os.getenv("UPDATE_CHANNEL_ID", "0"))
UPDATE_INTERVAL_SECONDS = max(300, int(os.getenv("UPDATE_CHECK_INTERVAL_SECONDS", "21600")))


class UpdateChecker:
    def __init__(self) -> None:
        self.task: asyncio.Task[None] | None = None
        self.last_announced_commit: str | None = None

    async def _git(self, *arguments: str) -> tuple[int, str]:
        process = await asyncio.create_subprocess_exec(
            "git",
            *arguments,
            cwd=PROJECT_DIRECTORY,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()
        output = (stdout or stderr).decode("utf-8", errors="replace").strip()
        return process.returncode, output

    async def check_once(self, client: discord.Client) -> None:
        """Prueft origin/main und meldet einen neuen Commit hoechstens einmal."""
        if UPDATE_CHANNEL_ID == 0:
            return

        fetch_status, fetch_output = await self._git("fetch", "--quiet", "origin", "main")
        if fetch_status != 0:
            print(f"Update-Pruefung fehlgeschlagen: {fetch_output}")
            return

        local_status, local_commit = await self._git("rev-parse", "HEAD")
        remote_status, remote_commit = await self._git("rev-parse", "origin/main")
        if local_status != 0 or remote_status != 0 or local_commit == remote_commit:
            return

        if remote_commit == self.last_announced_commit:
            return

        channel = client.get_channel(UPDATE_CHANNEL_ID)
        if not isinstance(channel, discord.abc.Messageable):
            print(f"Update-Channel mit ID {UPDATE_CHANNEL_ID} wurde nicht gefunden.")
            return

        _, commit_message = await self._git("log", "-1", "--format=%s", "origin/main")
        embed = discord.Embed(
            title="Bot-Update verfuegbar",
            description="Auf GitHub ist eine neuere Version des TechTalk-Bots bereit.",
            color=discord.Color.orange(),
        )
        embed.add_field(name="Neuer Commit", value=f"`{remote_commit[:7]}`", inline=True)
        embed.add_field(name="Aktueller Commit", value=f"`{local_commit[:7]}`", inline=True)
        if commit_message:
            embed.add_field(name="Aenderung", value=commit_message[:1024], inline=False)
        embed.set_footer(text="Zum Installieren: git pull && systemctl restart techtalk-bot")
        await channel.send(embed=embed)
        self.last_announced_commit = remote_commit

    async def _run(self, client: discord.Client) -> None:
        while True:
            try:
                await self.check_once(client)
            except Exception as error:
                print(f"Unerwarteter Fehler bei der Update-Pruefung: {error}")
            await asyncio.sleep(UPDATE_INTERVAL_SECONDS)

    def start(self, client: discord.Client) -> None:
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._run(client))


update_checker = UpdateChecker()
