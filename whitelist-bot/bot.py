"""Bot Discord do obsługi whitelisty serwera Minecraft.

Przebieg:
1. Gracz wpisuje /whitelista nick:<nick> -> bot wysyła zgłoszenie na kanał adminów.
2. Admin klika "Zatwierdź" lub "Odrzuć" pod zgłoszeniem.
3. Admin wpisuje /zrobplik -> bot generuje plik z liniami "/whitelist add <nick>".
"""
from __future__ import annotations

import io
import logging
import re

import discord
from discord import app_commands

from config import Config
from storage import STATUS_APPROVED, STATUS_REJECTED, Storage

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("whitelist-bot")

# Nick w Minecraft: 3-16 znaków, litery/cyfry/podkreślnik.
NICK_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,16}$")


class WhitelistBot(discord.Client):
    def __init__(self, config: Config) -> None:
        intents = discord.Intents.default()
        super().__init__(intents=intents)
        self.config = config
        self.storage = Storage()
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        # Widok trwały - przyciski działają nawet po restarcie bota.
        self.add_view(ApprovalView(self))
        register_commands(self)
        try:
            if self.config.guild_id:
                guild = discord.Object(id=self.config.guild_id)
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
            else:
                await self.tree.sync()
        except discord.Forbidden:
            log.error(
                "Nie udało się zarejestrować komend (403 Missing Access). "
                "Zaproś bota ponownie z zakresem 'applications.commands' "
                "i upewnij się, że GUILD_ID wskazuje serwer, na którym bot jest obecny."
            )
            raise

    async def on_ready(self) -> None:
        log.info("Zalogowano jako %s (id=%s)", self.user, self.user and self.user.id)


def is_admin(bot: WhitelistBot, member: discord.abc.User | discord.Member) -> bool:
    """Czy użytkownik może zatwierdzać zgłoszenia / robić plik."""
    if not isinstance(member, discord.Member):
        return False
    if member.guild_permissions.manage_guild or member.guild_permissions.administrator:
        return True
    if bot.config.admin_role_ids:
        return any(role.id in bot.config.admin_role_ids for role in member.roles)
    return False


def can_use_whitelista(bot: WhitelistBot, member: discord.abc.User | discord.Member) -> bool:
    """Czy użytkownik może użyć /whitelista (rola z WHITELIST_ROLE_ID, jeśli ustawiona)."""
    if bot.config.whitelist_role_id is None:
        return True
    if not isinstance(member, discord.Member):
        return False
    return any(role.id == bot.config.whitelist_role_id for role in member.roles)


def build_request_embed(nick: str, requester: discord.abc.User, status: str | None = None) -> discord.Embed:
    color = discord.Color.orange()
    title = "Nowe zgłoszenie whitelisty"
    if status == STATUS_APPROVED:
        color, title = discord.Color.green(), "Zgłoszenie zatwierdzone"
    elif status == STATUS_REJECTED:
        color, title = discord.Color.red(), "Zgłoszenie odrzucone"

    embed = discord.Embed(title=title, color=color)
    embed.add_field(name="Nick", value=f"`{nick}`", inline=True)
    embed.add_field(name="Zgłosił", value=requester.mention, inline=True)
    return embed


class ApprovalView(discord.ui.View):
    """Przyciski Zatwierdź / Odrzuć pod zgłoszeniem (widok trwały)."""

    def __init__(self, bot: WhitelistBot) -> None:
        super().__init__(timeout=None)
        self.bot = bot

    async def _handle(self, interaction: discord.Interaction, status: str) -> None:
        if not is_admin(self.bot, interaction.user):
            await interaction.response.send_message(
                "Tylko administrator może obsługiwać zgłoszenia.", ephemeral=True
            )
            return

        message = interaction.message
        if message is None:
            await interaction.response.send_message("Nie znaleziono zgłoszenia.", ephemeral=True)
            return

        req = self.bot.storage.resolve(message.id, status, interaction.user.id)
        if req is None:
            await interaction.response.send_message(
                "To zgłoszenie zostało już obsłużone.", ephemeral=True
            )
            return

        requester = interaction.guild.get_member(req.user_id) if interaction.guild else None
        mention = requester.mention if requester else req.user_name
        embed = discord.Embed(
            title="Zgłoszenie zatwierdzone" if status == STATUS_APPROVED else "Zgłoszenie odrzucone",
            color=discord.Color.green() if status == STATUS_APPROVED else discord.Color.red(),
        )
        embed.add_field(name="Nick", value=f"`{req.nick}`", inline=True)
        embed.add_field(name="Zgłosił", value=mention, inline=True)
        embed.add_field(
            name="Obsłużył", value=interaction.user.mention, inline=False
        )
        # Wyłącz przyciski po decyzji.
        for child in self.children:
            if isinstance(child, discord.ui.Button):
                child.disabled = True
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(
        label="Zatwierdź", style=discord.ButtonStyle.success, custom_id="whitelist:approve"
    )
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self._handle(interaction, STATUS_APPROVED)

    @discord.ui.button(
        label="Odrzuć", style=discord.ButtonStyle.danger, custom_id="whitelist:reject"
    )
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self._handle(interaction, STATUS_REJECTED)


def register_commands(bot: WhitelistBot) -> None:
    @bot.tree.command(name="whitelista", description="Zgłoś swój nick z Minecraft do whitelisty.")
    @app_commands.describe(nick="Twój nick w grze (3-16 znaków: litery, cyfry, _).")
    async def whitelista(interaction: discord.Interaction, nick: str) -> None:
        if not can_use_whitelista(bot, interaction.user):
            await interaction.response.send_message(
                "Nie masz uprawnień, aby zgłaszać nick do whitelisty.", ephemeral=True
            )
            return

        nick = nick.strip()
        if not NICK_PATTERN.match(nick):
            await interaction.response.send_message(
                "Nieprawidłowy nick. Dozwolone: 3-16 znaków (litery, cyfry, podkreślnik).",
                ephemeral=True,
            )
            return

        if bot.storage.has_pending_or_approved(nick):
            await interaction.response.send_message(
                f"Nick `{nick}` już czeka na akceptację lub jest zatwierdzony.",
                ephemeral=True,
            )
            return

        channel = _resolve_admin_channel(bot, interaction)
        if channel is None:
            await interaction.response.send_message(
                "Kanał adminów nie jest skonfigurowany. Skontaktuj się z administracją.",
                ephemeral=True,
            )
            return

        req = bot.storage.add_request(nick, interaction.user.id, str(interaction.user))
        embed = build_request_embed(nick, interaction.user)
        sent = await channel.send(embed=embed, view=ApprovalView(bot))
        bot.storage.set_message_id(nick, interaction.user.id, sent.id)

        await interaction.response.send_message(
            f"Zgłoszono nick `{nick}`. Poczekaj na akceptację administratora.",
            ephemeral=True,
        )

    @bot.tree.command(
        name="zrobplik",
        description="(Admin) Wygeneruj plik z komendami /whitelist add dla zatwierdzonych nicków.",
    )
    async def zrobplik(interaction: discord.Interaction) -> None:
        if not is_admin(bot, interaction.user):
            await interaction.response.send_message(
                "Tej komendy może użyć tylko administrator.", ephemeral=True
            )
            return

        nicks = bot.storage.approved_nicks()
        if not nicks:
            await interaction.response.send_message(
                "Brak zatwierdzonych nicków do wygenerowania.", ephemeral=True
            )
            return

        content = "\n".join(f"/whitelist add {nick}" for nick in nicks) + "\n"
        file = discord.File(io.BytesIO(content.encode("utf-8")), filename="whitelist.txt")
        await interaction.response.send_message(
            f"Wygenerowano plik dla {len(nicks)} zatwierdzonych nicków.",
            file=file,
            ephemeral=True,
        )


def _resolve_admin_channel(
    bot: WhitelistBot, interaction: discord.Interaction
) -> discord.abc.Messageable | None:
    if bot.config.admin_channel_id:
        channel = bot.get_channel(bot.config.admin_channel_id)
        if isinstance(channel, (discord.TextChannel, discord.Thread)):
            return channel
    return None


def main() -> None:
    config = Config.load()
    bot = WhitelistBot(config)
    bot.run(config.token)


if __name__ == "__main__":
    main()
