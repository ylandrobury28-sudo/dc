    await interaction.followup.send(
        f"Added one strike to {member.mention}. They now have "
        f"**{count}/{STRIKE_LIMIT} strikes**.",
        ephemeral=True,
    )


@bot.tree.command(
    name="remove_strike",
    description="Remove one strike from a member.",
    guild=GUILD,
)
@app_commands.describe(member="The member to remove a strike from")
@app_commands.checks.has_permissions(administrator=True)
async def remove_strike(interaction: discord.Interaction, member: discord.Member):
    count_before = get_strike_count(interaction.guild.id, member.id)
    if count_before == 0:
        await interaction.response.send_message(
            f"{member.mention} has no strikes to remove.", ephemeral=True
        )
        return

    count = change_strike_count(interaction.guild.id, member.id, -1)
    await interaction.response.send_message(
        f"Removed one strike from {member.mention}. They now have "
        f"**{count}/{STRIKE_LIMIT} strikes**.",
        ephemeral=True,
    )

    try:
        await member.send(
            f"An administrator removed one strike from you in **{interaction.guild.name}**. "
            f"You now have **{count}/{STRIKE_LIMIT} strikes**."
        )
    except discord.Forbidden:
        pass


@bot.tree.command(
    name="check_strikes",
    description="Check how many strikes a member has.",
    guild=GUILD,
)
@app_commands.describe(member="The member to check")
@app_commands.checks.has_permissions(administrator=True)
async def check_strikes(interaction: discord.Interaction, member: discord.Member):
    count = get_strike_count(interaction.guild.id, member.id)
    await interaction.response.send_message(
        f"{member.mention} has **{count}/{STRIKE_LIMIT} strikes**.",
        ephemeral=True,
    )


@add_strike.error
@remove_strike.error
@check_strikes.error
async def strike_command_error(interaction: discord.Interaction, error):
    if isinstance(error, app_commands.MissingPermissions):
        message = "Only administrators can manage or check strikes."
    else:
        message = f"Something went wrong: {error}"
        print("[STRIKE ERROR]", repr(error))

    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


# ==========================================
# STARTUP
# ==========================================

@bot.event
async def setup_hook():
    bot.add_view(ApplicationButtons())
    bot.add_view(ReviewButtons())
    synced = await bot.tree.sync(guild=GUILD)
    print("Geregistreerde commando's:", [f"/{c.name}" for c in synced])


@bot.event
async def on_ready():
    print("--------------------------------")
    print(f"Bot online: {bot.user} (ID: {bot.user.id})")
    guild = bot.get_guild(GUILD_ID)
    if guild is None:
        print(f"[WARNING] Bot is NOT in server {GUILD_ID}!")
        print("Servers the bot is in:")
        for g in bot.guilds:
            print(f"  - {g.name} ({g.id})")
    else:
        print(f"Server: {guild.name}")
        ch = guild.get_channel(REVIEW_CHANNEL_ID)
        if ch is None:
            print("[WARNING] Review channel is not visible to the bot.")
        else:
            mist = ontbrekende_rechten(ch, guild.me)
            print("Review channel permissions:", "OK" if not mist else f"MISSING {mist}")
    print("--------------------------------")


TOKEN = os.getenv("DISCORD_TOKEN") or input("Enter your bot token: ").strip()
if not TOKEN:
    raise RuntimeError("Bot token is missing!")

bot.run(TOKEN)
