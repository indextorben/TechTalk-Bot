import discord 

class PollView(discord.ui.View): 
    def __init__(self, question: str, options: list(str)): 
        super().__init__(timeout=None)

        self.question = question
        self.option = option
        self.votes: dict[int, int] = {}

        for index, option in enumerate(options): 
            button = discord.ui.Button(
                label=option, 
                style=discord.ButtonStyle.primary, 
                custom_id=f"poll_option_{indx}",
            )

            async def vote_callback(
                interaction: discord.Interaction, 
                selected_index: int = index, 
            ): 
                self.votes[interaction.user.id] = selected_index

                results = []
                for option_index, option_name in enumerate(self.option): 
                    vote_count = list(self.votes.values()).count(option_index)
                    results.append(f"**{option_name}** - {vote_count} Stimme(n)")

                embed = discord.Embed(
                    title="📊 Live-Umfrage",
                    description=f"**{self.question}**\n\n" + "\n".join(results),
                    color=discord.Color.blurple(),
                )
                embed.set_footer(text=f"Insgesamt {len(self.votes)} Stimme(n)")

                await interaction.response.edit_message(embed=embed, view=self)

            button.callback = vote_callback
            self.add_item(button)

async def create_poll(message: discord.Message) -> None: 
    # Beispiel: 
    # !poll Welche Sprache? | Python | JavaScript | Rust 
    parts = [part.strip() for part in message.content[len("!poll"):].split("|")]

    question = parts[0]
    options = [option for option in parts[1:] if option]

    if not question or len(options) < 2:
        await message.channel.send(
            "Nutze den Befehl so:\n"
            "`!poll Deine Frage | Antwort 1 | Antwort 2`"
        )
        return 

    if len(options) > 5: 
        await message.channel.send(
            "Eine Umfrage darf maximal 5 Antwortmöglichkeiten haben."
        )
        return
    
    embed = discord.Embed(
        title="📊 Live-Umfrage",
        description=f"**{question}**\n\n" + "\n".join(
            f"**{option}** — 0 Stimme(n)" for option in options
        ),
        color=discord.Color.blurple(), 
    ) 
    embed.set_footer(text="Klicke auf eine Antwort. Du kannst deine Antwort ändern.")

    await message.channel.send(
        embed=embed,
        view=PollView(question, options),
    )
    