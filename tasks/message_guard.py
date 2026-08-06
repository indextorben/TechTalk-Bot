from pathlib import Path
import sqlite3
import time


DATABASE_PATH = Path(__file__).resolve().parent.parent / "bot_data.sqlite3"


def claim_message(message_id: int) -> bool:
    """Lässt jede Discord-Nachricht nur durch genau einen lokalen Bot-Prozess."""
    connection = sqlite3.connect(DATABASE_PATH, timeout=5)
    try:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS processed_discord_messages (
                    message_id INTEGER PRIMARY KEY,
                    created_at INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                "DELETE FROM processed_discord_messages WHERE created_at < ?",
                (int(time.time()) - 60 * 60 * 24,),
            )
            connection.execute(
                "INSERT INTO processed_discord_messages (message_id, created_at) VALUES (?, ?)",
                (message_id, int(time.time())),
            )
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        connection.close()
