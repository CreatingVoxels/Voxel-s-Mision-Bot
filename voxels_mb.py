import discord
import os
from discord.ext import commands

TOKEN = os.environ.get("TOKEN")
MOD_CHANNEL_ID = int(os.environ.get("MOD_CHANNEL_ID"))
CANAL_MISIONES_ID = int(os.environ.get("CANAL_MISIONES_ID"))

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)


# ── Ventana para "Personalizado" (el usuario escribe su misión) ───────────
class VentanaPersonalizado(discord.ui.Modal, title="Misión personalizada"):
    descripcion = discord.ui.TextInput(
        label="¿Qué misión quieres hacer?",
        style=discord.TextStyle.paragraph,
        placeholder="Describe la misión que tienes en mente...",
        required=True
    )

    def __init__(self, autor: discord.User):
        super().__init__()
        self.autor = autor

    async def on_submit(self, interaccion: discord.Interaction):
        vista = VistaDificultad(
            autor=self.autor,
            categoria="Personalizado",
            emoji="✍",
            descripcion_personalizada=self.descripcion.value
        )
        await interaccion.response.edit_message(
            content="Ahora elige la dificultad:",
            view=vista
        )


# ── Ventana que le aparece al mod para escribir la misión ─────────────────
class VentanaMision(discord.ui.Modal, title="Escribir misión"):
    mision = discord.ui.TextInput(
        label="Descripción de la misión",
        style=discord.TextStyle.paragraph,
        placeholder="Describe la misión del usuario...",
        required=True
    )
    recompensa = discord.ui.TextInput(
        label="Recompensa",
        style=discord.TextStyle.short,
        placeholder="Ej: 500 monedas, espada legendaria...",
        required=True
    )

    def __init__(self, usuario: discord.User, categoria: str, emoji: str, dificultad: str, mensaje_ticket: discord.Message, descripcion_personalizada: str = None):
        super().__init__()
        self.usuario = usuario
        self.categoria = categoria
        self.emoji = emoji
        self.dificultad = dificultad
        self.mensaje_ticket = mensaje_ticket
        self.descripcion_personalizada = descripcion_personalizada

    async def on_submit(self, interaccion: discord.Interaction):
        colores = {"Fácil": discord.Color.green(), "Medio": discord.Color.orange(), "Difícil": discord.Color.red()}
        emojis_dif = {"Fácil": "🟢", "Medio": "🟡", "Difícil": "🔴"}

        try:
            embed = discord.Embed(
                title=f"📜 Tu misión de {self.emoji} {self.categoria}",
                color=colores.get(self.dificultad, discord.Color.gold())
            )
            if self.descripcion_personalizada:
                embed.add_field(name="Tu propuesta", value=self.descripcion_personalizada, inline=False)
            embed.add_field(name="Misión", value=self.mision.value, inline=False)
            embed.add_field(name="Dificultad", value=f"{emojis_dif[self.dificultad]} {self.dificultad}", inline=True)
            embed.add_field(name="Recompensa", value=f"🏆 {self.recompensa.value}", inline=True)
            embed.set_footer(text=f"Misión asignada por {interaccion.user.display_name}")
            await self.usuario.send(embed=embed)

            await interaccion.response.send_message(
                f"✅ Misión enviada a {self.usuario.mention}.",
                ephemeral=True
            )

            embed_cerrado = discord.Embed(
                title="🔒 Ticket cerrado",
                color=discord.Color.dark_gray()
            )
            embed_cerrado.add_field(name="Usuario", value=self.usuario.mention)
            embed_cerrado.add_field(name="Categoría", value=f"{self.emoji} {self.categoria}")
            embed_cerrado.add_field(name="Dificultad", value=f"{emojis_dif[self.dificultad]} {self.dificultad}")
            embed_cerrado.add_field(name="Misión enviada", value=self.mision.value, inline=False)
            embed_cerrado.add_field(name="Recompensa", value=f"🏆 {self.recompensa.value}", inline=False)
            embed_cerrado.set_footer(text=f"Gestionado por {interaccion.user.display_name}")
            await self.mensaje_ticket.edit(embed=embed_cerrado, view=None)

        except discord.Forbidden:
            await interaccion.response.send_message(
                f"❌ No se pudo enviar el mensaje a {self.usuario.mention}. Tiene los mensajes privados cerrados.",
                ephemeral=True
            )


# ── Botón que le aparece al mod para asignar la misión ───────────────────
class VistaAsignar(discord.ui.View):
    def __init__(self, usuario: discord.User, categoria: str, emoji: str, dificultad: str, descripcion_personalizada: str = None):
        super().__init__(timeout=None)
        self.usuario = usuario
        self.categoria = categoria
        self.emoji = emoji
        self.dificultad = dificultad
        self.descripcion_personalizada = descripcion_personalizada
        self.usado = False

    @discord.ui.button(label="✏ Escribir y enviar misión", style=discord.ButtonStyle.green)
    async def asignar(self, interaccion: discord.Interaction, boton: discord.ui.Button):
        if self.usado:
            await interaccion.response.send_message(
                "❌ Este ticket ya fue gestionado por otro moderador.",
                ephemeral=True
            )
            return

        self.usado = True
        await interaccion.response.send_modal(
            VentanaMision(
                self.usuario,
                self.categoria,
                self.emoji,
                self.dificultad,
                interaccion.message,
                self.descripcion_personalizada
            )
        )


# ── Botones de dificultad ─────────────────────────────────────────────────
class VistaDificultad(discord.ui.View):
    def __init__(self, autor: discord.User, categoria: str, emoji: str, descripcion_personalizada: str = None):
        super().__init__(timeout=60)
        self.autor = autor
        self.categoria = categoria
        self.emoji = emoji
        self.descripcion_personalizada = descripcion_personalizada

    async def interaction_check(self, interaccion: discord.Interaction) -> bool:
        if interaccion.user.id != self.autor.id:
            await interaccion.response.send_message("❌ Estas opciones no son para ti.", ephemeral=True)
            return False
        return True

    async def enviar_a_mods(self, interaccion: discord.Interaction, dificultad: str):
        canal_mods = interaccion.guild.get_channel(MOD_CHANNEL_ID)
        emojis_dif = {"Fácil": "🟢", "Medio": "🟡", "Difícil": "🔴"}

        if canal_mods:
            embed = discord.Embed(
                title="📋 Nueva solicitud de misión",
                color=discord.Color.orange()
            )
            embed.add_field(name="Usuario", value=self.autor.mention)
            embed.add_field(name="Categoría", value=f"{self.emoji} {self.categoria}")
            embed.add_field(name="Dificultad", value=f"{emojis_dif[dificultad]} {dificultad}")
            if self.descripcion_personalizada:
                embed.add_field(name="Propuesta del usuario", value=self.descripcion_personalizada, inline=False)
            embed.set_footer(text=f"ID: {self.autor.id}")
            await canal_mods.send(
                embed=embed,
                view=VistaAsignar(self.autor, self.categoria, self.emoji, dificultad, self.descripcion_personalizada)
            )

        await interaccion.response.edit_message(
            content=f"✅ ¡Solicitud enviada! Un moderador te asignará una misión de **{self.emoji} {self.categoria}** — **{dificultad}** pronto.",
            view=None
        )
        self.stop()

    @discord.ui.button(label="🟢 Fácil", style=discord.ButtonStyle.green)
    async def facil(self, interaccion, boton):
        await self.enviar_a_mods(interaccion, "Fácil")

    @discord.ui.button(label="🟡 Medio", style=discord.ButtonStyle.blurple)
    async def medio(self, interaccion, boton):
        await self.enviar_a_mods(interaccion, "Medio")

    @discord.ui.button(label="🔴 Difícil", style=discord.ButtonStyle.red)
    async def dificil(self, interaccion, boton):
        await self.enviar_a_mods(interaccion, "Difícil")


# ── Botones de categorías ─────────────────────────────────────────────────
class VistaCategorias(discord.ui.View):
    def __init__(self, autor: discord.User):
        super().__init__(timeout=60)
        self.autor = autor

    async def interaction_check(self, interaccion: discord.Interaction) -> bool:
        if interaccion.user.id != self.autor.id:
            await interaccion.response.send_message("❌ Estas opciones no son para ti.", ephemeral=True)
            return False
        return True

    async def ir_a_dificultad(self, interaccion: discord.Interaction, categoria: str, emoji: str):
        vista = VistaDificultad(autor=self.autor, categoria=categoria, emoji=emoji)
        await interaccion.response.edit_message(
            content="Ahora elige la dificultad:",
            view=vista
        )
        self.stop()

    @discord.ui.button(label="⚔ Combate", style=discord.ButtonStyle.red)
    async def combate(self, interaccion, boton):
        await self.ir_a_dificultad(interaccion, "Combate", "⚔")

    @discord.ui.button(label="🔍 Exploración", style=discord.ButtonStyle.blurple)
    async def exploracion(self, interaccion, boton):
        await self.ir_a_dificultad(interaccion, "Exploración", "🔍")

    @discord.ui.button(label="🏆 Reto", style=discord.ButtonStyle.green)
    async def reto(self, interaccion, boton):
        await self.ir_a_dificultad(interaccion, "Reto", "🏆")

    @discord.ui.button(label="🎒 Item", style=discord.ButtonStyle.gray)
    async def item(self, interaccion, boton):
        await self.ir_a_dificultad(interaccion, "Item", "🎒")

    @discord.ui.button(label="✍ Personalizado", style=discord.ButtonStyle.gray)
    async def personalizado(self, interaccion, boton):
        await interaccion.response.send_modal(VentanaPersonalizado(autor=self.autor))
        self.stop()


# ── Botón principal del panel ─────────────────────────────────────────────
class VistaMision(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="📜 Pedir misión", style=discord.ButtonStyle.green, custom_id="pedir_mision")
    async def pedir_mision(self, interaccion: discord.Interaction, boton: discord.ui.Button):
        vista = VistaCategorias(autor=interaccion.user)
        await interaccion.response.send_message(
            "¿Qué tipo de misión quieres?",
            view=vista,
            ephemeral=True
        )


# ── Al arrancar el bot, publica el panel automáticamente ─────────────────
@bot.event
async def on_ready():
    bot.add_view(VistaMision())
    print(f"Bot listo: {bot.user}")

    canal = bot.get_channel(CANAL_MISIONES_ID)
    if canal:
        async for mensaje in canal.history(limit=20):
            if mensaje.author == bot.user and mensaje.embeds:
                if mensaje.embeds[0].title == "🗺 Sistema de Misiones":
                    print("El panel ya existe, no se duplica.")
                    return

        embed = discord.Embed(
            title="🗺 Sistema de Misiones",
            description="Haz clic en el botón para solicitar una misión.",
            color=discord.Color.gold()
        )
        await canal.send(embed=embed, view=VistaMision())

bot.run(TOKEN)
