async def delete_user_messages(message):
    if not message.author.guild_permissions.administrator:
        await message.channel.send("Du hast keine Berechtigung dafür.")
        return

    if len(message.mentions) == 0:
        await message.channel.send("Bitte erwähne einen Benutzer. Beispiel: `!delete @User 10`")
        return

    mentioned_user = message.mentions[0]
    parts = message.content.split()

    if len(parts) < 3:
        limit = 10
    else:
        try:
            limit = int(parts[2])
        except ValueError:
            await message.channel.send("Bitte gib eine gültige Zahl für die Anzahl der zu löschenden Nachrichten an.")
            return

    deleted = await message.channel.purge(
        limit=limit,
        check=lambda msg: msg.author == mentioned_user,
    )

    await message.channel.send(
        f"{len(deleted)} Nachrichten von {mentioned_user.display_name} gelöscht.",
        delete_after=5,
    )
