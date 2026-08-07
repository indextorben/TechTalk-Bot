import discord 

RULES_CHANNEL_NAME = "📜-regeln"

async def unlock_member(member:discord.Member): 
    """Entfernt die Sperren, die ein neues Mitglied beim Beitritt erhalten hat."""
    for category in member.guild.categories:
        await category.set_permissions(member, overwrite=None)

    for channel in member.guild.channels:
        if not isinstance(channel, discord.CategoryChannel):
            await channel.set_permissions(member, overwrite=None)

class RulesAcceptanceView(discord.ui.View): 
    def __init__(self):
        #timeout=None macht den Button nach einem Bot-Neustart weiterhin nutzbar. 
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Nutzungsbedingungen aktzeptieren",
        style=discord.ButtonStyle.success,
        emoji="✅",
        custom_id="accept_server_rules",
    )
    async def accept_rules(
        self, 
        interaction: discord.Interaction, 
        button: discord.ui.Button, 
    ): 
        if not isinstance(interaction.user, discord.Member):
            return 

        # Die Rechte-Aktualisierung kann mehrere Sekunden dauern. Discord muss
        # innerhalb von drei Sekunden eine erste Antwort erhalten.
        await interaction.response.defer(ephemeral=True, thinking=True)

        try:
            await unlock_member(interaction.user)
        except discord.Forbidden:
            await interaction.followup.send(
                "Ich kann die Channel-Berechtigungen nicht ändern. "
                "Der Bot benötigt **Kanäle verwalten**.",
                ephemeral=True,
            )
            return
        except discord.HTTPException:
            await interaction.followup.send(
                "Die Freischaltung konnte gerade nicht abgeschlossen werden. "
                "Bitte versuche es erneut.",
                ephemeral=True,
            )
            return

        await interaction.followup.send(
            "✅ Danke! Du hast die Nutzungsbedingungen akzeptiert. "
            "Die übrigen Bereiche des Servers sind jetzt freigeschaltet.",
            ephemeral=True,
        )
        
