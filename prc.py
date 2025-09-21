import os
import discord
from discord.ext import commands
from flask import Flask
import threading

# ----------------- Config -----------------
BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("⚠️ Environment variable DISCORD_BOT_TOKEN not set!")

OWNER_ID = 1231940173965561897  # Discord owner ID

CRYPTO_QR_URL = "https://cdn.discordapp.com/attachments/1415267483333558302/1416015795791593603/qr-bc1qfntt0ln3canhpzkutmxresf68nkys4xh72fkzn.png"
UPI_QR_URL = "https://media.discordapp.net/attachments/1415267483333558302/1416015122891018353/share_image8599188850093283995.png"
UPI_ID = "8918724381@fam"

# ----------------- Discord Bot Setup -----------------
intents = discord.Intents.default()
intents.members = True
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# ----------------- Flask Server for Render / UptimeRobot -----------------
app = Flask("")

@app.route("/")
def home():
    return "Bot is running!"

def run():
    app.run(host="0.0.0.0", port=8080)

def keep_alive():
    t = threading.Thread(target=run)
    t.start()

# ----------------- Transaction Modal -----------------
class TransactionModal(discord.ui.Modal, title="Submit Payment"):
    transaction_id = discord.ui.TextInput(label="Transaction ID / UTR", required=True)

    def __init__(self, user, method, product, plan):
        super().__init__()
        self.user = user
        self.method = method
        self.product = product
        self.plan = plan

    async def on_submit(self, interaction: discord.Interaction):
        try:
            dm = await self.user.create_dm()
            await dm.send(f"✅ Transaction ID received for **{self.product} - {self.plan} ({self.method})**.\nPlease upload your payment screenshot here:")

            def check(msg: discord.Message):
                return msg.author == self.user and msg.attachments

            msg = await bot.wait_for("message", check=check, timeout=300)  # 5 min
            screenshot = msg.attachments[0]

            # Send info to owner
            owner = await bot.fetch_user(OWNER_ID)
            embed = discord.Embed(
                title="💰 New Payment",
                description=f"**User:** {self.user.mention}\n**Product:** {self.product}\n**Plan:** {self.plan}\n**Payment Method:** {self.method}\n**Txn ID:** {self.transaction_id.value}",
                color=discord.Color.gold()
            )
            await owner.send(embed=embed)
            await owner.send(file=await screenshot.to_file())

            # Create private ticket channel
            guild = interaction.guild
            overwrites = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                guild.me: discord.PermissionOverwrite(view_channel=True),
                self.user: discord.PermissionOverwrite(view_channel=True, send_messages=True),
                owner: discord.PermissionOverwrite(view_channel=True, send_messages=True)
            }
            ticket_channel = await guild.create_text_channel(f"ticket-{self.user.name}", overwrites=overwrites)
            await ticket_channel.send("👑 Owner coming soon... Please wait!")

            await interaction.response.send_message("✅ Payment submitted! A ticket has been created. Check your DMs.", ephemeral=True)

        except Exception as e:
            await interaction.response.send_message(f"❌ Something went wrong: {e}", ephemeral=True)

# ----------------- Payment Dropdown -----------------
class PaymentSelect(discord.ui.Select):
    def __init__(self, product, plan):
        self.product = product
        self.plan = plan
        options = [
            discord.SelectOption(label="Crypto", value="Crypto"),
            discord.SelectOption(label="UPI", value="UPI"),
        ]
        super().__init__(placeholder="Choose payment method...", options=options)

    async def callback(self, interaction: discord.Interaction):
        if self.values[0] == "Crypto":
            embed = discord.Embed(
                title="💳 Pay via Crypto",
                description=f"Send the required amount for **{self.product} - {self.plan}** using this QR.",
                color=discord.Color.green()
            )
            embed.set_image(url=CRYPTO_QR_URL)
        else:
            embed = discord.Embed(
                title="💳 Pay via UPI",
                description=f"Send the required amount for **{self.product} - {self.plan}** to UPI ID:\n`{UPI_ID}`",
                color=discord.Color.blue()
            )
            embed.set_image(url=UPI_QR_URL)

        view = discord.ui.View()
        view.add_item(discord.ui.Button(
            label="Submit Transaction ID",
            style=discord.ButtonStyle.primary,
            custom_id=f"submit_txn:{self.values[0]}:{self.product}:{self.plan}"
        ))

        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

class PaymentView(discord.ui.View):
    def __init__(self, product, plan):
        super().__init__(timeout=None)
        self.add_item(PaymentSelect(product, plan))

# ----------------- Plan Dropdown -----------------
class PlanSelect(discord.ui.Select):
    def __init__(self, product: str):
        self.product = product
        options = [
            discord.SelectOption(label="1 Day - 1$"),
            discord.SelectOption(label="1 Week - 2$"),
            discord.SelectOption(label="1 Month - 3$"),
            discord.SelectOption(label="Permanent - 4$"),
        ]
        super().__init__(placeholder="Select a plan...", options=options)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            f"👉 Choose payment method for **{self.product} - {self.values[0]}**:",
            view=PaymentView(self.product, self.values[0]),
            ephemeral=True
        )

class PlanView(discord.ui.View):
    def __init__(self, product: str):
        super().__init__(timeout=None)
        self.add_item(PlanSelect(product))

# ----------------- Product Dropdown -----------------
class ProductSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Brutal"),
            discord.SelectOption(label="Bypass"),
            discord.SelectOption(label="Internal"),
            discord.SelectOption(label="Silent Aim"),
            discord.SelectOption(label="Custom"),
            discord.SelectOption(label="Projects"),
        ]
        super().__init__(placeholder="Select a product...", options=options)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            f"👉 Now select a plan for **{self.values[0]}**:",
            view=PlanView(self.values[0]),
            ephemeral=True
        )

class ProductView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(ProductSelect())

# ----------------- Handle Submit Transaction Button -----------------
@bot.event
async def on_interaction(interaction: discord.Interaction):
    if interaction.type == discord.InteractionType.component:
        if interaction.data.get("custom_id", "").startswith("submit_txn:"):
            _, method, product, plan = interaction.data["custom_id"].split(":")
            await interaction.response.send_modal(TransactionModal(interaction.user, method, product, plan))

# ----------------- Slash command to attach dropdown -----------------
@bot.slash_command(name="post_embed", description="Attach ticket dropdown to an existing embed")
async def post_embed(ctx, channel_id: str, message_id: str):
    channel = bot.get_channel(int(channel_id))
    try:
        message = await channel.fetch_message(int(message_id))
        await message.edit(view=ProductView())
        await ctx.respond("✅ Dropdown added to the embed.", ephemeral=True)
    except Exception as e:
        await ctx.respond(f"❌ Error: {e}", ephemeral=True)

# ----------------- Bot ready -----------------
@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user}")
    keep_alive()

bot.run(BOT_TOKEN)
