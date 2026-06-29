import discord
import os
from discord.ext import commands

TOKEN = os.environ.get("TOKEN")
MOD_CHANNEL_ID = int(os.environ.get("MOD_CHANNEL_ID"))
CANAL_MISIONES_ID = int(os.environ.get("CANAL_MISIONES_ID"))

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# Guarda los IDs de usuarios con ticket abierto
tickets_abiertos = set()


# ── Ventana para que el usuario envíe su prueba ───────────────────────────
class VentanaPrueba(discord.ui.Modal, title="Enviar prueba de misión"):
    enlace = discord.ui.TextInput(
        label="Enlace de tu imagen o video",
        style=discord.TextStyle.short,
        placeholder="Pega aquí el enlace de tu prueba (imgur, youtube, etc)...",
        required=True
    )
    comentario = discord.ui.TextInput(
        label="Comentario (opcional)",
        style=discord.TextStyle.paragraph,
        placeholder="¿Algo que quieras añadir?",
        required=False
    )

    def __init__(self, usuario: discord.User, categoria: str, emoji: str, mensaje_ticket: discord.Message):
        super().__init__()
        self.usuario = usuario
        self.categoria = categoria
        self.emoji = emoji
        self.mensaje_ticket = mensaje_ticket

    async def on_submit(self, interaccion: discord.Interaction):
        # Editar el ticket de mods con la prueba del usuario
        embed_prueba = discord.Embed(
            title=f"📸 Prueba recibida — {self.emoji} {self.categoria}",
            color=discord.Color.blurple()
        )
        embed_prueba.add_field(name="Usuario", value=self.usuario.mention, inline=False)
        embed_prueba.add_field(name="Prueba", value=self.enlace.value, inline=False)
        if self.comentario.value:
            embed_prueba.add_field(name="Comentario", value=self.comentario.value, inline=False)
        embed_prueba.set_footer(text="Revisa la prueba y confirma o rechaza la misión")

        await self.mensaje_ticket.edit(
            embed=embed_prueba,
            view=VistaConfirmar(self.usuario, self.categoria, self.emoji, self.mensaje_ticket)
        )

        await interaccion.response.send_message(
            "✅ Prueba enviada a los moderadores. Espera su confirmación.",
            ephemeral=True
        )


# ── Vista para que el usuario envíe prueba ───────────────────────────────
class VistaEnviarPrueba(discord.ui.View):
    def __init__(self, usuario: discord.User, categoria: str, emoji: str, mensaje_ticket: discord.Message):
        super().__init__(timeout=None)
        self.usuario = usuario
        self.categoria = categoria
        self.emoji = emoji
        self.mensaje_ticket = mensaje_ticket

    @discord.ui.button(label="📸 Enviar prueba", style=discord.ButtonStyle.blurple, custom_id="enviar_prueba")
    async def enviar_prueba(self, interaccion: discord.Interaction, boton: discord.ui.Button):
        if interaccion.user.id != self.usuario.id:
            await interaccion.response.send_message("❌ Este botón no es para ti.", ephemeral=True)
            return
        await interaccion.response.send_modal(
            VentanaPrueba(self.usuario, self.categoria, self.emoji, self.mensaje_ticket)
        )


# ── Vista para que el mod confirme o rechace la misión ───────────────────
class VistaConfirmar(discord.ui.View):
    def __init__(self, usuario: discord.User, categoria: str, emoji: str, mensaje_ticket: discord.Message):
        super().__init__(timeout=None)
        self.usuario = usuario
        self.categoria = categoria
        self.emoji = emoji
        self.mensaje_ticket = mensaje_ticket
        self.gestionado = False

    @discord.ui.button(label="✅ Confirmar misión completada", style=discord.ButtonStyle.green)
    async def confirmar(self, interaccion: discord.Interaction, boton: discord.ui.Button):
        if self.gestionado:
            await interaccion.response.send_message("❌ Este ticket ya fue gestionado.", ephemeral=True)
            return
        self.gestionado = True

        # Liberar al usuario para que pueda abrir otro ticket
        tickets_abiertos.discard(self.usuario.id)

        # Avisar al usuario
        try:
            embed_completado = discord.Embed(
                title="🎉 ¡Misión completada!",
                description=f"Un moderador ha confirmado que completaste tu misión de **{self.emoji} {self.categoria}**. ¡Bien hecho!",
                color=discord.Color.green()
            )
            embed_completado.set_footer(text=f"Confirmado por {interaccion.user.display_name}")
            await self.usuario.send(embed=embed_completado)
        except discord.Forbidden:
            pass

        # Cerrar el ticket
        embed_cerrado = discord.Embed(
            title="🔒 Misión confirmada y ticket cerrado",
            color=discord.Color.dark_green()
        )
        embed_cerrado.add_field(name="Usuario", value=self.usuario.mention)
        embed_cerrado.add_field(name="Categoría", value=f"{self.emoji} {self.categoria}")
        embed_cerrado.set_footer(text=f"Confirmado por {interaccion.user.display_name}")
        await self.mensaje_ticket.edit(embed=embed_cerrado, view=None)

        await interaccion.response.send_message("✅ Misión confirmada y ticket cerrado.", ephemeral=True)

    @discord.ui.button(label="❌ Rechazar prueba", style=discord.ButtonStyle.red)
    async def rechazar(self, interaccion: discord.Interaction, boton: discord.ui.Button):
        if self.gestionado:
            await interaccion.response.send_message("❌ Este ticket ya fue gestionado.", ephemeral=True)
            return
        self.gestionado = True

        # Avisar al usuario que fue rechazado y que envíe otra prueba
        try:
            embed_rechazado = discord.Embed(
                title="❌ Prueba rechazada",
                description=f"Un moderador ha rechazado tu prueba para la misión de **{self.emoji} {self.categoria}**. Por favor envía otra prueba.",
                color=discord.Color.red()
            )
            embed_rechazado.set_footer(text=f"Rechazado por {interaccion.user.display_name}")
            await self.usuario.send(
                embed=embed_rechazado,
                view=VistaEnviarPrueba(self.usuario, self.categoria, self.emoji, self.mensaje_ticket)
            )
        except discord.Forbidden:
            pass

        # Volver al estado de espera de prueba
        embed_espera = discord.Embed(
            title=f"⏳ Esperando nueva prueba — {self.emoji} {self.categoria}",
            color=discord.Color.orange()
        )
        embed_espera.add_field(name="Usuario", value=self.usuario.mention)
        embed_espera.add_field(name="Estado", value="Prueba rechazada, esperando nueva prueba del usuario")
        embed_espera.set_footer(text=f"Rechazado por {interaccion.user.display_name}")
        await self.mensaje_ticket.edit(
            embed=embed_espera,
            view=VistaConfirmar(self.usuario, self.categoria, self.emoji, self.mensaje_ticket)
        )

        await interaccion.response.send_message("❌ Prueba rechazada. El usuario puede enviar otra.", ephemeral=True)


# ── Ventana para "Personalizado" ──────────────────────────────────────────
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
            # Enviar misión al usuario con botón para enviar prueba
            embed = discord.Embed(
                title=f"📜 Tu misión de {self.emoji} {self.categoria}",
                color=colores.get(self.dificultad, discord.Color.gold())
            )
            if self.descripcion_personalizada:
                embed.add_field(name="Tu propuesta", value=self.descripcion_personalizada, inline=False)
            embed.add_field(name="Misión", value=self.mision.value, inline=False)
            embed.add_field(name="Dificultad", value=f"{emojis_dif[self.dificultad]} {self.dificultad}", inline=True)
            embed.add_field(name="Recompensa", value=f"🏆 {self.recompensa.value}", inline=True)
            embed.set_footer(text="Cuando completes la misión, usa el botón de abajo para enviar tu prueba")

            await self.usuario.send(
                embed=embed,
                view=VistaEnviarPrueba(self.usuario, self.categoria, self.emoji, self.mensaje_ticket)
            )

            await interaccion.response.send_message(
                f"✅ Misión enviada a {self.usuario.mention}.",
                ephemeral=True
            )

            # Cerrar ticket hasta que el usuario envíe prueba
            embed_espera = discord.Embed(
                title=f"⏳ Misión asignada — esperando prueba",
                color=discord.Color.blurple()
            )
            embed_espera.add_field(name="Usuario", value=self.usuario.mention)
            embed_espera.add_field(name="Categoría", value=f"{self.emoji} {self.categoria}")
            embed_espera.add_field(name="Dificultad", value=f"{emojis_dif[self.dificultad]} {self.dificultad}")
            embed_espera.add_field(name="Misión", value=self.mision.value, inline=False)
            embed_espera.add_field(name="Recompensa", value=f"🏆 {self.recompensa.value}", inline=False)
            embed_espera.set_footer(text=f"Asignado por {interaccion.user.display_name} · Esperando prueba del usuario")
            await self.mensaje_ticket.edit(embed=embed_espera, view=None)

        except discord.Forbidden:
            tickets_abiertos.discard(self.usuario.id)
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
        if interaccion.user.id in tickets_abiertos:
            await interaccion.response.send_message(
                "❌ Ya tienes un ticket abierto. Completa tu misión actual antes de pedir otra.",
                ephemeral=True
            )
            return

        tickets_abiertos.add(interaccion.user.id)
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
