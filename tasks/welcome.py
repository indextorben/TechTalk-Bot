import discord 

async def welcome_user(member): 
    channel = discord.utils.get(member.guild.text_channels, name="start")

    if channel is None: 
        print("Channel 'start' wurde nicht gefunden.")
        return
    
    await channel.send(
        f"Willkommen {member.name} auf dem TechTalk Discord Server. Wir freuen uns, dass du hier bist!"
    )