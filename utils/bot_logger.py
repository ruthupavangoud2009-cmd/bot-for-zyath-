import discord
from datetime import datetime
from typing import Dict, Optional, Sequence, Tuple
from utils.database import db
from utils.embeds import standard_embed

LOG_CATEGORIES: Dict[str, Tuple[str, str, int, str]] = {
    "commands": ("log_commands", "⌨️ Command Executed", 0x5865F2, "Prefix & Slash commands run in the server"),
    "shop": ("log_shop", "🛍️ Shop & Orders", 0x57F287, "Orders, payments, restocks, coupons & catalog edits"),
    "moderation": ("log_moderation", "🛡️ Moderation", 0xED4245, "Bans, kicks, timeouts, warnings, purges & locks"),
    "messages": ("log_messages", "💬 Message Audit", 0xFEE75C, "Deleted, bulk-deleted, and edited messages"),
    "members": ("log_members", "👥 Member Activity", 0x3498DB, "Joins, leaves, role changes, nicknames & voice"),
    "tickets": ("log_tickets", "🎫 Ticket Activity", 0x9B59B6, "Ticket creation, claims, closes & invoices"),
    "games": ("log_games", "🎮 Games & Giveaways", 0xE91E63, "Minigame starts, winners, giveaways & payouts"),
    "errors": ("log_errors", "🚨 Bot Errors", 0xE74C3C, "Unexpected command exceptions & failures"),
    "server": ("log_server", "⚙️ Server & Bot Activity", 0x1ABC9C, "Channels, roles, branding & settings updates"),
}


def _truncate(text: Optional[str], limit: int = 1000) -> str:
    if text is None:
        return "—"
    s = str(text)
    if len(s) <= limit:
        return s
    return s[: max(0, limit - 3)] + "..."


async def resolve_log_channel(bot, guild_id: int, channel_id: int) -> Optional[discord.TextChannel]:
    if not channel_id or bot is None:
        return None
    guild = bot.get_guild(guild_id)
    channel = guild.get_channel(channel_id) if guild else bot.get_channel(channel_id)
    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except Exception:
            return None
    return channel


async def is_category_enabled(guild_id: int, category: str) -> Tuple[bool, Optional[int]]:
    cfg = await db.get_bot_log_settings(guild_id)
    ch_id = cfg.get("log_channel_id")
    if not ch_id or not cfg.get("enabled", True):
        return False, None
    meta = LOG_CATEGORIES.get(category)
    if meta:
        col = meta[0]
        if not cfg.get(col, True):
            return False, ch_id
    return True, int(ch_id)


async def send_bot_log(
    bot,
    guild_or_id,
    category: str,
    title: str,
    description: str = "",
    *,
    color: Optional[int] = None,
    actor: Optional[discord.abc.User] = None,
    fields: Optional[Sequence[Tuple[str, str, bool]]] = None,
    thumbnail: Optional[str] = None,
    footer: Optional[str] = None,
    force: bool = False,
) -> bool:
    """Send a structured audit log embed to the guild's configured bot log channel."""
    if not bot or not guild_or_id:
        return False

    guild_id = guild_or_id.id if hasattr(guild_or_id, "id") else int(guild_or_id)
    cfg = await db.get_bot_log_settings(guild_id)
    ch_id = cfg.get("log_channel_id")
    if not ch_id:
        return False
    if not force:
        if not cfg.get("enabled", True):
            return False
        meta = LOG_CATEGORIES.get(category)
        if meta and not cfg.get(meta[0], True):
            return False

    channel = await resolve_log_channel(bot, guild_id, int(ch_id))
    if channel is None:
        return False

    meta = LOG_CATEGORIES.get(category, ("enabled", "📋 Bot Log", 0x5865F2, "Activity"))
    badge_title = meta[1]
    embed_color = color if color is not None else meta[2]

    embed = standard_embed(
        title=f"{badge_title} • {_truncate(title, 180)}",
        description=_truncate(description, 3200) if description else None,
        color=embed_color,
        thumbnail=thumbnail or (actor.display_avatar.url if actor else None),
    )
    if actor:
        embed.set_author(
            name=f"{actor} ({actor.id})",
            icon_url=actor.display_avatar.url,
        )

    if fields:
        for name, value, inline in list(fields)[:12]:
            embed.add_field(
                name=_truncate(name, 200),
                value=_truncate(value, 1000) or "—",
                inline=inline,
            )

    embed.timestamp = datetime.utcnow()
    embed.set_footer(text=footer or f"Kyoka Bot Logs • Category: {category.upper()}")

    try:
        await channel.send(embed=embed)
        return True
    except (discord.Forbidden, discord.HTTPException):
        return False
