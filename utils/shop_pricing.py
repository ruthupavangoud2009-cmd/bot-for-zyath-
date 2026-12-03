import discord
from typing import Dict, Any, Optional
from utils.database import db


async def calculate_order_pricing(
    guild_id: int,
    user_id: int,
    base_usd: float,
    *,
    consume_coupon: bool = False,
) -> Dict[str, Any]:
    """Compute final USD price after Flash Sale, VIP Loyalty Tier, and active Coupon discounts."""
    base = round(max(0.01, float(base_usd)), 2)
    running = base

    flash = await db.get_active_flash_sale(guild_id)
    flash_pct = float(flash["percent"]) if flash else 0.0
    flash_label = flash.get("label", "Flash Sale") if flash else None
    flash_saved = round(running * (flash_pct / 100.0), 2) if flash_pct > 0 else 0.0
    running = max(0.01, round(running - flash_saved, 2))

    tier = await db.get_user_loyalty_tier(guild_id, user_id)
    vip_pct = float(tier["discount_percent"]) if tier else 0.0
    vip_name = tier["tier_name"] if tier else None
    vip_saved = round(running * (vip_pct / 100.0), 2) if vip_pct > 0 else 0.0
    running = max(0.01, round(running - vip_saved, 2))

    coupon = await db.get_active_coupon(guild_id, user_id)
    coupon_pct = float(coupon["discount_percent"]) if coupon else 0.0
    coupon_code = coupon["code"] if coupon else None
    coupon_saved = round(running * (coupon_pct / 100.0), 2) if coupon_pct > 0 else 0.0
    running = max(0.01, round(running - coupon_saved, 2))

    if consume_coupon and coupon_code:
        await db.use_coupon(guild_id, coupon_code)
        await db.clear_active_coupon(guild_id, user_id)

    credit_bal = await db.get_store_credit(guild_id, user_id)

    return {
        "base_usd": base,
        "final_usd": round(running, 2),
        "total_saved": round(max(0.0, base - running), 2),
        "flash_percent": flash_pct,
        "flash_label": flash_label,
        "flash_saved": flash_saved,
        "vip_tier": vip_name,
        "vip_percent": vip_pct,
        "vip_saved": vip_saved,
        "coupon_code": coupon_code,
        "coupon_percent": coupon_pct,
        "coupon_saved": coupon_saved,
        "store_credit_usd": credit_bal,
    }


def format_pricing_lines(pricing: Dict[str, Any]) -> str:
    """Build a crisp discount breakdown string for checkout embeds & invoices."""
    lines = []
    if pricing["flash_percent"] > 0:
        lines.append(f"🔥 **{pricing['flash_label']} ({pricing['flash_percent']}% OFF):** `-${pricing['flash_saved']:.2f}`")
    if pricing["vip_tier"] and pricing["vip_percent"] > 0:
        lines.append(f"👑 **VIP Tier `{pricing['vip_tier']}` ({pricing['vip_percent']}% OFF):** `-${pricing['vip_saved']:.2f}`")
    if pricing["coupon_code"] and pricing["coupon_percent"] > 0:
        lines.append(f"🎟️ **Promo `{pricing['coupon_code']}` ({pricing['coupon_percent']}% OFF):** `-${pricing['coupon_saved']:.2f}`")
    return "\n".join(lines)


async def sync_member_loyalty_role(guild: Optional[discord.Guild], user_id: int) -> Optional[str]:
    """Grant earned VIP loyalty tier Discord role if configured on the server."""
    if not guild:
        return None
    tier = await db.get_user_loyalty_tier(guild.id, user_id)
    if not tier or not tier.get("role_id"):
        return tier["tier_name"] if tier else None
    member = guild.get_member(user_id)
    role = guild.get_role(int(tier["role_id"]))
    if member and role and role not in member.roles:
        try:
            await member.add_roles(role, reason=f"Reached Shop VIP Loyalty Tier: {tier['tier_name']}")
        except Exception:
            pass
    return tier["tier_name"]
