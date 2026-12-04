import os
import discord
from discord import app_commands
from discord.ext import commands

# ==========================================
# CONFIGURATION
# ==========================================

GUILD_ID = 1456270103682482323

# Channel where admins review applications
REVIEW_CHANNEL_ID = 1481306497236336733

# (Optional) fixed channel for the panel. Set to 0 to place the panel
# in the channel where you run /setup_application (recommended).
INFO_CHANNEL_ID = 0

CREATOR_ROLE = "Creator"
TRUSTED_ROLE = "Trusted Member"

GUILD = discord.Object(id=GUILD_ID)

TYPES = {
    "creator": {"naam": "Creator", "rol": CREATOR_ROLE},
    "trusted": {"naam": "Trusted Member", "rol": TRUSTED_ROLE},
}

# ==========================================
# BOT SETUP
# ==========================================

intents = discord.Intents.default()
intents.members = True  # Zet "Server Members Intent" aan in de Developer Portal

bot = commands.Bot(command_prefix="!", intents=intents)


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def ontbrekende_rechten(channel, member):
    """Returns a list of permissions the bot is missing in this channel."""
    p = channel.permissions_for(member)
    nodig = {
        "View Channel": p.view_channel,
        "Send Messages": p.send_messages,
        "Embed Links": p.embed_links,
    }
    return [naam for naam, ok in nodig.items() if not ok]


async def haal_kanaal(guild, channel_id):
    channel = guild.get_channel(channel_id)
    if channel is None:
        try:
            channel = await guild.fetch_channel(channel_id)
        except (discord.NotFound, discord.Forbidden):
            return None
    return channel


# ==========================================
# APPLICATION FORM
# ==========================================

class ApplicationForm(discord.ui.Modal):

    def __init__(self, type_key):
        self.type_key = type_key
        self.type_naam = TYPES[type_key]["naam"]
        super().__init__(title=f"{self.type_naam} application")

        self.ing = discord.ui.TextInput(label="ING", max_length=100)
        self.dcn = discord.ui.TextInput(label="DCN", max_length=100)
        self.mcn = discord.ui.TextInput(label="MCN", max_length=100)
        self.add_item(self.ing)
        self.add_item(self.dcn)
        self.add_item(self.mcn)

        self.youtube = None
        if type_key == "creator":
            self.youtube = discord.ui.TextInput(
                label="YouTube Name", max_length=100
            )
            self.add_item(self.youtube)

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        channel = await haal_kanaal(interaction.guild, REVIEW_CHANNEL_ID)
        if channel is None:
            await interaction.followup.send(
                "Review channel not found or access denied. "
                "Please report this to an admin.",
                ephemeral=True,
            )
            print(f"[ERROR] Review channel {REVIEW_CHANNEL_ID} is not accessible.")
            return

        mist = ontbrekende_rechten(channel, interaction.guild.me)
        if mist:
            await interaction.followup.send(
                "De bot kan niet posten in het review-kanaal. "
                "Please report this to an admin.",
                ephemeral=True,
            )
            print(f"[ERROR] Review channel is missing permissions: {', '.join(mist)}")
            return

        embed = discord.Embed(title="New Application", color=discord.Color.blue())
        embed.add_field(
            name="Applicant",
            value=f"{interaction.user.mention} ({interaction.user.id})",
            inline=False,
        )
        embed.add_field(name="Type", value=self.type_naam, inline=False)
        embed.add_field(name="ING", value=self.ing.value)
        embed.add_field(name="DCN", value=self.dcn.value)
        embed.add_field(name="MCN", value=self.mcn.value)
        if self.youtube:
            embed.add_field(
                name="YouTube Name", value=self.youtube.value, inline=False
            )
        # Data for the buttons (also works after a restart)
        embed.set_footer(text=f"{interaction.user.id}|{self.type_key}")

        await channel.send(embed=embed, view=ReviewButtons())

        try:
            await interaction.user.send(
                f"Your **{self.type_naam}** application has been submitted! "
                "An admin will review it soon."
            )
        except discord.Forbidden:
            pass

        await interaction.followup.send(
            "Your application was submitted successfully!", ephemeral=True
        )


# ==========================================
# PANEL BUTTONS
# ==========================================

class ApplicationButtons(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Creator",
        style=discord.ButtonStyle.primary,
        custom_id="application:creator",
    )
    async def creator(self, interaction: discord.Interaction, button):
        await interaction.response.send_modal(ApplicationForm("creator"))

    @discord.ui.button(
        label="Trusted Member",
        style=discord.ButtonStyle.success,
        custom_id="application:trusted",
    )
    async def trusted(self, interaction: discord.Interaction, button):
        await interaction.response.send_modal(ApplicationForm("trusted"))


# ==========================================
# ADMIN REVIEW BUTTONS
# ==========================================

class ReviewButtons(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    async def interaction_check(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                "Only administrators can review applications!",
                ephemeral=True,
            )
            return False
        return True

    @staticmethod
    def lees_gegevens(interaction):
        embed = interaction.message.embeds[0]
        user_id, type_key = embed.footer.text.split("|")
        return embed, int(user_id), type_key

    @discord.ui.button(
        label="Accept",
        style=discord.ButtonStyle.success,
        custom_id="review:accept",
    )
    async def accept(self, interaction: discord.Interaction, button):
        await interaction.response.defer()
        embed, user_id, type_key = self.lees_gegevens(interaction)
        rol_naam = TYPES[type_key]["rol"]
        type_naam = TYPES[type_key]["naam"]

        role = discord.utils.get(interaction.guild.roles, name=rol_naam)
        if role is None:
            await interaction.followup.send(
                f"Role '{rol_naam}' does not exist!", ephemeral=True
            )
            return

        try:
            member = await interaction.guild.fetch_member(user_id)
        except discord.NotFound:
            await interaction.followup.send(
                "The applicant is no longer in the server.", ephemeral=True
            )
            return

        try:
            await member.add_roles(role, reason="Application accepted")
        except discord.Forbidden:
            await interaction.followup.send(
                "I cannot assign this role. Move the bot role ABOVE "
                f"'{rol_naam}' in Server Settings -> Roles.",
                ephemeral=True,
            )
            return

        embed.color = discord.Color.green()
        embed.add_field(
            name="Status",
            value=f"Accepted by {interaction.user.mention}",
            inline=False,
        )
        await interaction.message.edit(embed=embed, view=None)

        try:
            await member.send(
                f"Congratulations! Your **{type_naam}** application has been accepted. "
                f"You have been given the **{rol_naam}** role."
            )
        except discord.Forbidden:
            pass

    @discord.ui.button(
        label="Reject",
        style=discord.ButtonStyle.danger,
        custom_id="review:reject",
    )
    async def reject(self, interaction: discord.Interaction, button):
        await interaction.response.defer()
        embed, user_id, type_key = self.lees_gegevens(interaction)
        type_naam = TYPES[type_key]["naam"]

        embed.color = discord.Color.red()
        embed.add_field(
            name="Status",
            value=f"Rejected by {interaction.user.mention}",
            inline=False,
        )
        await interaction.message.edit(embed=embed, view=None)

        try:
            member = await interaction.guild.fetch_member(user_id)
            await member.send(
                f"Unfortunately, your **{type_naam}** application has been rejected."
            )
        except (discord.NotFound, discord.Forbidden):
            pass


# ==========================================
# SLASH COMMAND
# ==========================================

@bot.tree.command(
    name="setup_application",
    description="Post the application panel (Creator and Trusted Member)",
    guild=GUILD,
)
@app_commands.describe(kanaal="Channel for the panel (blank = this channel)")
@app_commands.checks.has_permissions(administrator=True)
async def setup_application(
    interaction: discord.Interaction,
    kanaal: discord.TextChannel = None,
):
    await interaction.response.defer(ephemeral=True)

    if kanaal is None:
        if INFO_CHANNEL_ID:
            kanaal = await haal_kanaal(interaction.guild, INFO_CHANNEL_ID)
        else:
            kanaal = interaction.channel

    if kanaal is None:
        await interaction.followup.send(
            "Channel not found or the bot does not have access to it.",
            ephemeral=True,
        )
        return

    mist = ontbrekende_rechten(kanaal, interaction.guild.me)
    if mist:
        await interaction.followup.send(
            f"The bot is missing permissions in {kanaal.mention}:\n"
            + "\n".join(f"- {m}" for m in mist)
            + "\n\nGrant these permissions to the BOT in: Edit Channel -> Permissions "
            "(also check the channel category).",
            ephemeral=True,
        )
        return

    embed = discord.Embed(
        title="Community Applications",
        description=(
            "Choose an application below:\n\n"
            "🔵 **Creator**\nApply for the Creator role.\n\n"
            "🟢 **Trusted Member**\nApply for the Trusted Member role."
        ),
        color=discord.Color.blue(),
    )
    embed.set_footer(text="Please complete all fields.")

    try:
        await kanaal.send(embed=embed, view=ApplicationButtons())
    except discord.Forbidden:
        await interaction.followup.send(
            "Discord denied access (Missing Access). Check the "
            "BOT permissions in the channel and its category.",
            ephemeral=True,
        )
        return

    await interaction.followup.send(
        f"Panel posted in {kanaal.mention}!", ephemeral=True
    )


@setup_application.error
async def setup_error(interaction: discord.Interaction, error):
    if isinstance(error, app_commands.MissingPermissions):
        msg = "Only administrators can use this command."
    else:
        msg = f"Something went wrong: {error}"
        print("[ERROR]", repr(error))
    if interaction.response.is_done():
        await interaction.followup.send(msg, ephemeral=True)
    else:
        await interaction.response.send_message(msg, ephemeral=True)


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