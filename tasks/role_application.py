import discord 

ROLE_APPLICATION_CHANNEL_NAME = "📌-rollen"

class ApplicationDecisionView(discord.ui.View): 
    def __init__(self, guild_id: int, applicant_id: int, role_id: int): 
        super().__init__(timeout=604800)
        self.guild_id = guild_id
        self.applicant_id = applicant_id
        self.role_id = role_id

    async def get_data(self, interaction: discord.Interaction): 
        guild = interaction.client.get_guild(self.guild_id)

        if guild is None:
            await interaction.response.send_message(
                "Der Server wurde nicht gefunden.", ephemeral=True
            )
            return None
        
        admin = guild.get_member(interaction.user.id) 
        if admin is None or not admin.guild_permissions.administrator: 
            await interaction.response.send_message(
                "Nur der Server-Administrator dürfen Bewerbungen bearbeiten.", 
                ephemeral=True, 
            )
            return None
        
        applicant = guild.get_member(self.applicant_id)
        role = guild.get_role(self.role_id)

        if applicant is None or role is None: 
            await interaction.response.send_message(
                "Nutzer oder Rolle existieren nicht mehr", ephemeral=True
            )
            return None 
        
        return guild, applicant, role
    
    @discord.ui.button(label="Annehmen", style=discord.ButtonStyle.success, emoji="✅")
    async def accept(
        self, 
        interaction: discord.Interaction, 
        button: discord.ui.Button,
    ): 
        data = await self.get_data(interaction)
        if data is None: 
            return
        
        guild, applicant, role = data

        await interaction.response.defer(ephemeral=True)

        bot_member = guild.get_member(interaction.client.user.id)
        if bot_member is None or role >= bot_member.top_role: 
            await interaction.followup.send(
                "Ich kann diese Rolle nicht vergeben. Meine Bot-Rolle muss "
                "in den Servereinstellungen über dieser Rolle stehen.",
                ephemeral=True,
            )
            return
        
        await applicant.add_roles(
            role, 
            reason=f"Bewerbung akzeptiert von {interaction.user}", 
        )

        for child in self.children:
            child.disabled = True

        await interaction.message.edit(
            content=(
                f"✅ **Bewerbung angenommen**\n"
                f"Rolle: {role.mention}\n"
                f"Nutzer: {applicant.mention}\n"
                f"Entschieden von: {interaction.user.mention}"
            ), 
            view=self,
        )

        try: 
            await applicant.send(
                f"✅ Deine Bewerbung für die Rolle **{role.name}** "
                f"auf **{guild.name}** wurde angenommen."
            )
        except discord.Forbidden: 
            pass
    
        await interaction.followup.send(
            "Rolle wurde vergeben.", ephemeral=True
        )

    @discord.ui.button(label="Ablehnen", style=discord.ButtonStyle.danger, emoji="❌")
    async def decline(
        self, 
        interaction: discord.Interaction, 
        button: discord.ui.Button, 
    ):
        data = await self.get_data(interaction)
        if data is None: 
            return
        
        guild, applicant, role = data

        await interaction.response.defer(ephemeral=True)

        for child in self.children:
            child.disabled = True

        await interaction.message.edit(
            content=(
                f"❌ **Bewerbung abgelehnt**\n"
                f"Rolle: {role.mention}\n"
                f"Nutzer: {applicant.mention}\n"
                f"Entschieden von: {interaction.user.mention}"
            ),
            view=self, 
        )

        try: 
            await applicant.send(
                f"❌ Deine Bewerbung für die Rolle **{role.name}** "
                f"auf **{guild.name}** wurde abgelehnt."
            )
        except discord.Forbidden:
            pass

        await interaction.followup.send(
            "Bewerbung wurde abgelehnt", ephemeral=True
        )

async def send_role_application(message: discord.Message): 
    # Format: !bewerben @Rolle Begründung
    if message.guild is None:
        return

    if message.channel.name != ROLE_APPLICATION_CHANNEL_NAME:
        await message.channel.send(
            f"Nutze Bewerbungen bitte im Channel `{ROLE_APPLICATION_CHANNEL_NAME}`."
        )
        return

    if not message.role_mentions: 
        await message.channel.send(
            "Format: `!bewerben @Rolle Deine Begründung`"
        )
        return
    
    role = message.role_mentions[0]
    reason = message.content.replace("!bewerben", "", 1)
    reason = reason.replace(role.mention, "", 1).strip()

    if not reason: 
        await message.channel.send(
            "Bitte schreibe auch eine Begründung.\n"
            "Format: `!bewerben @Rolle Deine Begründung`"
        )
        return
    
    if role.is_default() or role.managed or role.permissions.administrator:
        await message.channel.send("Für diese Rolle kann keine Bewerbung erstellt werden.")
        return

    bot_member = message.guild.me
    if bot_member is None or role >= bot_member.top_role:
        await message.channel.send(
            "Diese Rolle kann der Bot nicht vergeben. "
            "Die Bot-Rolle muss über ihr stehen."
        )
        return

    embed = discord.Embed(
        title="📌 Neue Rollenbewerbung",
        color=discord.Color.orange(),
    )
    embed.add_field(name="Bewerber", value=message.author.mention, inline=False)
    embed.add_field(name="Gewünschte Rolle", value=role.mention, inline=False)
    embed.add_field(name="Begründung", value=reason, inline=False)

    view = ApplicationDecisionView(
        guild_id=message.guild.id,
        applicant_id=message.author.id,
        role_id=role.id,
    )

    admins = [
        member
        for member in message.guild.members
        if member.guild_permissions.administrator and not member.bot
    ]

    sent_count = 0
    for admin in admins:
        try:
            await admin.send(embed=embed, view=view)
            sent_count += 1
        except discord.Forbidden:
            # Admin hat DMs für den Server deaktiviert.
            continue

    if sent_count == 0:
        await message.channel.send(
            "Die Bewerbung konnte keinem Admin privat gesendet werden. "
            "Admins müssen Direktnachrichten für diesen Server erlauben."
        )
        return

    await message.channel.send(
        f"✅ Deine Bewerbung für {role.mention} wurde an die Administratoren gesendet."
    )
