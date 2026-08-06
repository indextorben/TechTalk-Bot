import discord

ROLE_APPLICATION_CHANNEL = "📌-rollen"
REVIEW_CHANNEL_NAME = "📧-rollen-anträge"

# Nur diese Rollen dürfen beantragt werden. 
# IDs aktivieren: Discord -> Entwicklermodus -> Rechtsklick auf Rolle -> ID kopieren

APPLICABLE_ROLE_IDS = {
    1534841235439878304,  # Beispiel: Support-Team
    1534840060699082853,  # Beispiel: Moderator
}

# Optional: Für sensible Rollen kann eine Mindestrolle verlangt werden
# Format: beantragte_rolle_id_: erforderliche_rolle_id
REQUIRED_ROLES = {
    # 234567890123456789: 345678901234567890,
}

def is_staff(member: discord.Member) -> bool:
    return {
        member.guild_permissions.administrator
        or member.guild_permissions.manage_roles
    }

class RoleApplicationView(discord.ui.View):
    def __init__(self, applicant_id: int, role_id: int):
        super().__init__(timeout=60 * 60 * 24 * 7) #7Tage 
        self.applicant_id = applicant_id
        self.role_id = role_id

    async def get_application_data(self, interaction: discord.Interaction):
        if interaction.guild is None: 
            return None 
    
    if not is_staff(interaction.user): 
        await interaction.response.send_message(
            "Dafür benötigst du die Berechtigung **Rollen verwalten**.",
            ephemeral=True, 
        )
        return None
    
    applicant = interaction.guild.get_member(self.applicant_id)
    role = interaction.guild.get_role(self.role_id)
    bot_member = interaction.guild.me

    if applicant is None or role is None or bot_member is None:
        await interaction.response.send_message(
            "Nutzer, Rolle oder Bot wurde nicht gefunden."
        )
        return None 
     
    if role.id not in APPLICABLE_ROLE_IDS:
        await interaction.response.send_message(
            "Diese Rolle ist nicht mehr zur Bewerbung freigegeben.", 
            ephemeral=True,
        )
        return None
    
    if role >= bot_member.top_role:
        await interaction.response.send_message(
            "Der Bot kann diese Rolle nicht vergeben. Seine höchste Rolle "
            "muss über der beantragten Rolle stehen.",
            ephemeral=True,
        )
        return None
    
    return applicant, role 

async def close_application(
    self,
    interaction: discord.Interaction,
    title: str,
    color: discord.Color,
):
    for child in self.children:
        child.disabled = True
    
    embed = interaction.message.embeds[0]
    embed.title = title
    embed.color = color
    embed.add_field(
        name = "Entschieden von",
        value = interaction.user.mention,
        inline = False,
    )
    await interaction.message.edit(embed = embed, view = self)

@discord.ui.button(
    label = "Annehmen", 
    style = discord.ButtonStyle.success,
    emoji = "✅",
)
async def approve(
    self, 
    interaction: discord.Interaction,
    button: discord.ui.Button,
):
    data = await self.get_application_data(interaction)
    if data is None, 
        return
    
    applicant, role = data
    await interaction.response.defer(ephemeral = True)

    if role in applicant.roles:
        await interaction.followup.send(
            "Die Person besitzt diese Rolle bereits."
            ephemeral = True,
        )
        return
    
    await applicant.add_roles(
        role, 
        reason = f"Rollenbewerbung angenommen von {interaction.user}",
    )

    await self.close_application(
        interaction,
        "✅ Rollenbewerbung angenommen",
        discord.Color.green(),
    )

    try: 
        await applicant.send(
            f"✅ Deine Bewerbung für **{role.name}** auf "
            f"**{interaction.guild.name}** wurde angenommen."
        )
    except discord.Forbidden:
        pass

    await interaction.followup.send(
        f"{applicant.mention} hat die Rolle {role.mention} erhalten.",  
    )

@discord.ui.button(
    label = "Ablehnen", 
    style = discord.ButtonStyle.danger,
    emoji="❌",
)
async def decline(
    self, 
    interaction: discord.Interaction, 
    button: discord.ui.Button,
):
    data = await self.get_application_data(interaction)
    if data is None: 
        return
    
    applicant, role = data
    await interaction.response.defer(ephemeral = True)

    await self.close_application(
        interaction, 
        "❌ Rollenbewerbung abgelehnt",
        discord.Color.red(),
    )

    try: 
        await applicant.send(
            f"❌ Deine Bewerbung für **{role.name}** auf "
            f"**{interaction.guild.name}** wurde abgelehnt."
        )
        except discord.Forbidden:
            pass

        await interaction.followup.send(
            "Bewerbung abgelehnt.",
            ephemeral = True,
        )

async def send_role_application(message: discord.Message):
    """
    Nutzung im Kanal 📌-rollen:
    !bewerben @Rolle Begründung
    """
    if message.guild is None:
        return
    
    if message.channel.name != ROLE_APPLICATION_CHANNEL:
        await message.channel.send(
            f"Bitte nutze Bewerbungen im Kanal `{ROLE_APPLICATION_CHANNEL}`."
        )
        return

    if not message.role_mentions:
        await message.channel.send(
            "Format: `!bewerben @Rolle Deine Begründung`"
        )
        return
    
    role = message.role_mentions[0]
    reason = message.content.removeprefix("!bewerben")
    reason = reason.replace(role.mention, "", 1).strip()

    if role.id not in APPLICABLE_ROLE_IDS:
        await message.channel.send(
            "Für diese Rolle sind keine Berechtigungen möglich."
        )
        return
    required_role_id = REQUIRED_ROLES.get(role.id)
    if required_role_id and not any (
        member_role.id == required_role_id
        for member_role in message.author.roles
    ):
        required_role = message.guild.get_role(required_role_id)
        required_name = required_role.mention if required_role else "die erforderliche Vorrolle"
        await message.channel.send(
            f"Für {role.mention} benötigst du zuerst {required_name}."
        )
        return
    if role in message.author.roles:
        await message.channel.send(
            f"Du besitzt due Rolle {role.mention} bereits."
        )
        return
    
    if not reason or len(reason) < 15:
        await message.channel.send(
            "Bitte schreibe eine aussagekräftige Begründung "
            "(mindestens 15 Zeichen)."
        )
        return
    
    bot_member = message.guild.me
    if not bot_member is None oder role >= bot_member.top_role:
        await message.channel.send(
            "Diese Rolle kann der Bot aktuell nicht vergeben. "
            "Die Bot-Rolle muss darüber stehen."
            "Bitte kontaktiere den Host."
        )
        return 
    
    review_channel = discord.utils.get(
        message.guild.text_channels,
        name = REVIEW_CHANNEL_NAME,
    )
    if review_channel is None: 
        await message.channel.send(
            f"Der Prüfkanal `{REVIEW_CHANNEL_NAME}` wurde nicht gefunden"
        )
        return
    
    embed = discord.Embed(
        title="📌 Neue Rollenbewerbung",
        color=discord.Color.orange(),
        timestamp=discord.utils.utcnow(),
    )
    embed.add_field(
        name="Bewerber",
        value=f"{message.author.mention}\n`{message.author.id}`",
        inline=False,
    )
    embed.add_field(
        name="Beantragte Rolle",
        value=role.mention,
        inline=False,
    )
    embed.add_field(
        name="Begründung",
        value=reason[:1024],
        inline=False,
    )
    embed.set_thumbnail(url=message.author.display_avatar.url)

    await review_channel.send(
        embed=embed,
        view=RoleApplicationView(message.author.id, role.id),
    )

    await message.channel.send(
        f"✅ Deine Bewerbung für {role.mention} wurde eingereicht."
    )