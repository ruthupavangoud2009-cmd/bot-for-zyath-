import discord
from discord.ext import commands
import random
import re
import secrets
import time
from typing import Optional
from utils.database import db
from utils.embeds import standard_embed, success_embed, error_embed, info_embed
from utils.bot_logger import send_bot_log
from utils.shop_pricing import sync_member_loyalty_role


def _parse_duration_seconds(duration_str: str) -> Optional[int]:
    m = re.match(r"^(\d+)([smhd])$", duration_str.strip().lower())
    if not m:
        return None
    val, unit = int(m.group(1)), m.group(2)
    mult = {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]
    return max(60, min(val * mult, 86400 * 30))


class ShopFaqSelect(discord.ui.Select):
    def __init__(self, faqs: list):
        options = [
            discord.SelectOption(
                label=f["question"][:90],
                description=(f["answer"][:95] if f.get("answer") else "Click to read answer"),
                value=str(f["id"]),
                emoji="❓",
            )
            for f in faqs[:25]
        ]
        self.faqs_map = {str(f["id"]): f for f in faqs}
        super().__init__(placeholder="❓ Select a FAQ Question to Read...", options=options)

    async def callback(self, interaction: discord.Interaction):
        faq = self.faqs_map.get(self.values[0])
        if not faq:
            return await interaction.response.send_message("FAQ not found.", ephemeral=True)
        embed = info_embed(faq["question"], faq["answer"])
        await interaction.response.send_message(embed=embed, ephemeral=True)


class ShopFaqView(discord.ui.View):
    def __init__(self, faqs: list):
        super().__init__(timeout=180)
        if faqs:
            self.add_item(ShopFaqSelect(faqs))


class ShopPro(commands.Cog):
    """Next-level e-commerce features: Flash Sales, VIP Loyalty Tiers, Store Credit, Gift Cards, Mystery Boxes, Referrals & FAQs."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ==========================================
    # 1. FLASH SALES ($flashsale)
    # ==========================================
    @commands.group(name="flashsale", aliases=["sale", "happyhour"], invoke_without_command=True, help="View or manage store-wide Flash Sales. E.g. $flashsale start 25 2h Weekend Sale")
    async def flashsale_group(self, ctx: commands.Context):
        sale = await db.get_active_flash_sale(ctx.guild.id)
        if not sale:
            return await ctx.send(embed=info_embed(
                "Flash Sale Status",
                "No active flash sale right now.\n*Admins can start one with `$flashsale start <percent> <duration> [label]` (e.g. `$flashsale start 20 2h Weekend Sale`).*",
            ))
        embed = standard_embed(
            title=f"🔥 ACTIVE FLASH SALE • {sale['label']}",
            description=(
                f"💥 **Store-Wide Discount:** `{sale['percent']}% OFF` every item automatically!\n"
                f"⏳ **Ends:** <t:{int(sale['ends_at'])}:R> (<t:{int(sale['ends_at'])}:F>)\n\n"
                f"*Open `$shop` or `$cart checkout` — the discount applies automatically!*"
            ),
            color=0xED4245,
        )
        await ctx.send(embed=embed)

    @flashsale_group.command(name="start", help="Launch a timed store-wide flash sale. E.g. $flashsale start 25 2h Weekend Deal")
    @commands.has_permissions(administrator=True)
    async def flashsale_start(self, ctx: commands.Context, percent: float, duration: str, *, label: str = "Flash Sale"):
        secs = _parse_duration_seconds(duration)
        if not secs:
            return await ctx.send(embed=error_embed("Invalid Duration", "Use `10m`, `2h`, or `1d` (e.g. `$flashsale start 25 2h Weekend Madness`)."))
        ends_at = int(time.time()) + secs
        sale = await db.set_flash_sale(ctx.guild.id, percent, ends_at, label.strip())
        await send_bot_log(
            self.bot, ctx.guild, "shop", f"Flash Sale Started • {sale['percent']}% OFF",
            f"**Label:** {sale['label']} • Ends <t:{ends_at}:R>", actor=ctx.author,
        )
        await ctx.send(embed=success_embed(
            "🔥 Flash Sale Launched!",
            f"**{sale['label']}** is LIVE with **{sale['percent']}% OFF** across the entire store!\n⏳ Ends <t:{ends_at}:R>.",
        ))

    @flashsale_group.command(name="stop", aliases=["end", "cancel"], help="Stop the currently running flash sale.")
    @commands.has_permissions(administrator=True)
    async def flashsale_stop(self, ctx: commands.Context):
        stopped = await db.stop_flash_sale(ctx.guild.id)
        if stopped:
            await send_bot_log(self.bot, ctx.guild, "shop", "Flash Sale Ended", "Admin ended active flash sale.", actor=ctx.author)
            await ctx.send(embed=info_embed("Flash Sale Ended", "The active store-wide flash sale has been stopped."))
        else:
            await ctx.send(embed=info_embed("No Active Sale", "There was no active flash sale running."))

    # ==========================================
    # 2. VIP LOYALTY TIERS ($loyalty)
    # ==========================================
    @commands.group(name="loyalty", aliases=["viptiers", "shoptiers"], invoke_without_command=True, help="View your VIP Loyalty status, automatic checkout discount, and server tiers.")
    async def loyalty_group(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        target = member or ctx.author
        spend = await db.get_customer_lifetime_spend(ctx.guild.id, target.id)
        tiers = await db.get_loyalty_tiers(ctx.guild.id)
        curr_tier = await db.get_user_loyalty_tier(ctx.guild.id, target.id)

        if not tiers:
            return await ctx.send(embed=info_embed(
                "VIP Loyalty Program",
                "No VIP loyalty tiers are configured yet.\n*Admins can add one with `$loyalty setup VIP 50 10 @VIP`!*",
            ))

        next_tier = next((t for t in tiers if float(t["min_spend_usd"]) > spend), None)
        tier_name = curr_tier["tier_name"] if curr_tier else "Standard Customer"
        disc = float(curr_tier["discount_percent"]) if curr_tier else 0.0

        progress = ""
        if next_tier:
            needed = float(next_tier["min_spend_usd"])
            ratio = min(1.0, spend / max(0.01, needed))
            filled = round(ratio * 10)
            bar = "🟦" * filled + "⬜" * (10 - filled)
            progress = f"\n📈 **Next Tier (`{next_tier['tier_name']}` at `${needed:,.2f}`):**\n{bar} `${spend:,.2f} / ${needed:,.2f}`"
        else:
            progress = "\n🏆 **Maximum VIP Tier Reached!**"

        tier_lines = []
        for t in tiers:
            role_txt = f" + <@&{t['role_id']}>" if t.get("role_id") else ""
            tier_lines.append(
                f"• **{t['tier_name']}** — Spend `${float(t['min_spend_usd']):,.2f}`+ ➔ **{t['discount_percent']}% OFF**{role_txt}"
            )
        tiers_list = "\n".join(tier_lines)

        embed = standard_embed(
            title=f"👑 VIP Loyalty Profile • {target.display_name}",
            description=(
                f"💎 **Current Tier:** `{tier_name}` (**{disc}% Automatic Checkout Discount**)\n"
                f"💵 **Lifetime Spend:** `${spend:,.2f} USD`{progress}\n\n"
                f"__**Server VIP Tiers:**__\n{tiers_list}"
            ),
            color=0xF1C40F,
            thumbnail=target.display_avatar.url,
        )
        await ctx.send(embed=embed)

    @loyalty_group.command(name="setup", aliases=["add"], help="Create or update a VIP loyalty tier. E.g. $loyalty setup Gold 100 10 @GoldVIP")
    @commands.has_permissions(administrator=True)
    async def loyalty_setup(
        self, ctx: commands.Context, tier_name: str, min_spend_usd: float, discount_percent: float, role: Optional[discord.Role] = None
    ):
        rid = role.id if role else None
        pct = max(0.0, min(90.0, discount_percent))
        await db.upsert_loyalty_tier(ctx.guild.id, tier_name, max(0.0, min_spend_usd), pct, rid)
        await send_bot_log(
            self.bot, ctx.guild, "shop", f"VIP Tier Updated • {tier_name}",
            f"Min Spend: `${min_spend_usd:.2f}` • Discount: `{pct}%`", actor=ctx.author,
        )
        role_note = f" + auto-assign {role.mention}" if role else ""
        await ctx.send(embed=success_embed(
            "VIP Loyalty Tier Saved",
            f"👑 **{tier_name}** requires `${min_spend_usd:,.2f}` lifetime spend ➔ **{pct}% automatic discount**{role_note}!",
        ))

    @loyalty_group.command(name="remove", aliases=["del"], help="Delete a VIP loyalty tier by name. E.g. $loyalty remove Gold")
    @commands.has_permissions(administrator=True)
    async def loyalty_remove(self, ctx: commands.Context, *, tier_name: str):
        ok = await db.remove_loyalty_tier(ctx.guild.id, tier_name)
        if ok:
            await ctx.send(embed=success_embed("Tier Removed", f"Deleted VIP tier `{tier_name}`."))
        else:
            await ctx.send(embed=error_embed("Not Found", f"No tier named `{tier_name}`."))

    # ==========================================
    # 3. STORE CREDIT & GIFT CARDS ($storecredit, $giftcard)
    # ==========================================
    @commands.group(name="storecredit", aliases=["credit", "sc"], invoke_without_command=True, help="Check your or another member's USD Store Credit balance.")
    async def storecredit_group(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        target = member or ctx.author
        bal = await db.get_store_credit(ctx.guild.id, target.id)
        embed = standard_embed(
            title=f"💳 Store Credit • {target.display_name}",
            description=(
                f"💵 **Available Balance:** `${bal:,.2f} USD`\n\n"
                f"*Redeem gift cards with `$giftcard redeem <CODE>` and spend credit anytime inside purchase tickets or `$cart checkout`!*"
            ),
            color=0x2ECC71,
            thumbnail=target.display_avatar.url,
        )
        await ctx.send(embed=embed)

    @storecredit_group.command(name="add", help="Admin: credit USD store balance to a member. E.g. $storecredit add @user 15")
    @commands.has_permissions(administrator=True)
    async def storecredit_add(self, ctx: commands.Context, member: discord.Member, amount_usd: float):
        if amount_usd <= 0:
            return await ctx.send(embed=error_embed("Invalid Amount", "Enter a positive USD amount."))
        new_bal = await db.add_store_credit(ctx.guild.id, member.id, amount_usd)
        await send_bot_log(
            self.bot, ctx.guild, "shop", "Store Credit Issued",
            f"Added `${amount_usd:.2f}` credit to {member.mention} (New balance: `${new_bal:.2f}`).", actor=ctx.author,
        )
        await ctx.send(embed=success_embed("Store Credit Added", f"Credited **${amount_usd:,.2f}** to {member.mention}. Balance: **${new_bal:,.2f}**!"))

    @storecredit_group.command(name="remove", help="Admin: deduct USD store balance from a member. E.g. $storecredit remove @user 5")
    @commands.has_permissions(administrator=True)
    async def storecredit_remove(self, ctx: commands.Context, member: discord.Member, amount_usd: float):
        if amount_usd <= 0:
            return await ctx.send(embed=error_embed("Invalid Amount", "Enter a positive USD amount."))
        new_bal = await db.add_store_credit(ctx.guild.id, member.id, -amount_usd)
        await ctx.send(embed=info_embed("Store Credit Deducted", f"{member.mention}'s store credit is now **${new_bal:,.2f}**."))

    @commands.group(name="giftcard", aliases=["gc"], invoke_without_command=True, help="Create, redeem, or gift store Gift Cards! E.g. $giftcard redeem CODE")
    async def giftcard_group(self, ctx: commands.Context):
        bal = await db.get_store_credit(ctx.guild.id, ctx.author.id)
        await ctx.send(embed=info_embed(
            "🎁 Shop Gift Cards",
            f"Your current Store Credit: **${bal:,.2f} USD**\n\n"
            f"• `$giftcard redeem <CODE>` — Claim a gift card\n"
            f"• `$giftcard send @user <USD>` — Gift some of your store credit to a friend\n"
            f"• `$giftcard create <USD> [count]` — *Admin: generate gift card codes*\n"
            f"• `$giftcard list` — *Admin: inspect recent gift cards*",
        ))

    @giftcard_group.command(name="create", help="Admin: generate redeemable USD gift card code(s). E.g. $giftcard create 10 3")
    @commands.has_permissions(administrator=True)
    async def giftcard_create(self, ctx: commands.Context, amount_usd: float, count: int = 1):
        if amount_usd <= 0:
            return await ctx.send(embed=error_embed("Invalid Amount", "Amount must be greater than $0.00."))
        count = max(1, min(count, 10))
        codes = []
        for _ in range(count):
            code = f"KYOKA-{secrets.token_hex(4).upper()}"
            await db.create_giftcard(ctx.guild.id, code, amount_usd, ctx.author.id)
            codes.append(code)
        await send_bot_log(
            self.bot, ctx.guild, "shop", f"Gift Cards Created ({count}x)",
            f"Value: `${amount_usd:.2f}` each", actor=ctx.author,
        )
        codes_block = "\n".join(codes)
        await ctx.send(embed=success_embed(
            f"🎁 Generated {count} Gift Card(s)",
            f"**Value:** `${amount_usd:.2f} USD` each\n```\n{codes_block}\n```\nShare with buyers to claim via `$giftcard redeem <CODE>`!",
        ))

    @giftcard_group.command(name="redeem", help="Redeem a gift card code to add USD store credit. E.g. $giftcard redeem KYOKA-1A2B3C4D")
    async def giftcard_redeem(self, ctx: commands.Context, code: str):
        ok, amt, msg = await db.redeem_giftcard(ctx.guild.id, ctx.author.id, code)
        if not ok:
            return await ctx.send(embed=error_embed("Redeem Failed", msg))
        await send_bot_log(self.bot, ctx.guild, "shop", "Gift Card Redeemed", f"{ctx.author.mention} claimed `${amt:.2f}` (`{code.upper()}`).", actor=ctx.author)
        await ctx.send(embed=success_embed("🎉 Gift Card Claimed!", msg))

    @giftcard_group.command(name="send", help="Transfer part of your USD store credit to another user. E.g. $giftcard send @friend 10")
    async def giftcard_send(self, ctx: commands.Context, recipient: discord.Member, amount_usd: float):
        if recipient.bot or recipient.id == ctx.author.id:
            return await ctx.send(embed=error_embed("Invalid Recipient", "Pick another human member to gift credit to."))
        if amount_usd <= 0:
            return await ctx.send(embed=error_embed("Invalid Amount", "Enter a positive USD amount."))
        bal = await db.get_store_credit(ctx.guild.id, ctx.author.id)
        if bal < amount_usd:
            return await ctx.send(embed=error_embed("Insufficient Store Credit", f"You only have `${bal:,.2f}` store credit."))
        await db.add_store_credit(ctx.guild.id, ctx.author.id, -amount_usd)
        new_rec = await db.add_store_credit(ctx.guild.id, recipient.id, amount_usd)
        await send_bot_log(self.bot, ctx.guild, "shop", "Store Credit Gifted", f"{ctx.author.mention} sent `${amount_usd:.2f}` to {recipient.mention}.", actor=ctx.author)
        await ctx.send(embed=success_embed("🎁 Store Credit Sent!", f"{ctx.author.mention} gifted **${amount_usd:,.2f}** store credit to {recipient.mention} (their balance: `${new_rec:,.2f}`)!"))

    @giftcard_group.command(name="list", help="Admin: view recently generated gift cards and claim status.")
    @commands.has_permissions(administrator=True)
    async def giftcard_list(self, ctx: commands.Context):
        cards = await db.list_giftcards(ctx.guild.id)
        if not cards:
            return await ctx.send(embed=info_embed("Gift Cards", "No gift cards generated yet."))
        lines = []
        for c in cards[:15]:
            status = f"✅ Claimed by <@{c['redeemed_by']}>" if c.get("redeemed_by") else "🟢 Unclaimed"
            lines.append(f"• `{c['code']}` — `${float(c['amount_usd']):.2f}` ({status})")
        await ctx.send(embed=standard_embed(title="🎁 Store Gift Cards Ledger", description="\n".join(lines), color=0x2ECC71))

    # ==========================================
    # 4. MYSTERY BOXES ($mysterybox)
    # ==========================================
    @commands.group(name="mysterybox", aliases=["mbox", "crate"], invoke_without_command=True, help="View and open shop Mystery Boxes! E.g. $mysterybox open 1")
    async def mysterybox_group(self, ctx: commands.Context):
        boxes = await db.get_mystery_boxes(ctx.guild.id)
        if not boxes:
            return await ctx.send(embed=info_embed(
                "🎁 Mystery Boxes",
                "No Mystery Boxes configured yet.\n*Admins can create one with `$mysterybox create Starter Box | 5 | Nitro Basic, $3 Credit, 1 Month Spotify | Random loot!`*",
            ))
        embed = standard_embed(title=f"🎁 {ctx.guild.name} • Shop Mystery Boxes", color=0x9B59B6)
        for b in boxes:
            rewards_str = ", ".join(b.get("rewards", [])[:6]) or "Mystery prize"
            embed.add_field(
                name=f"📦 #{b['id']} • {b['name']} — `${float(b['price_usd']):.2f}` Store Credit",
                value=f"🎲 **Possible Drops:** {rewards_str}\n*Run `$mysterybox open {b['id']}` to roll!*",
                inline=False,
            )
        await ctx.send(embed=embed)

    @mysterybox_group.command(name="create", aliases=["add"], help="Admin: create a Mystery Box. E.g. $mysterybox create Gold Crate | 10 | Nitro, 2x Boost, VIP Role | Best drops")
    @commands.has_permissions(administrator=True)
    async def mysterybox_create(self, ctx: commands.Context, *, details: str):
        parts = [p.strip() for p in details.split("|")]
        if len(parts) < 3:
            return await ctx.send(embed=error_embed("Invalid Format", "Format: `$mysterybox create <Name> | <Price USD> | <Reward1, Reward2, ...> | [Description]`"))
        name = parts[0]
        try:
            price = float(parts[1].replace("$", "").strip())
        except ValueError:
            return await ctx.send(embed=error_embed("Invalid Price", "Specify a numeric USD price (e.g. `5` or `9.99`)."))
        rewards = [r.strip() for r in parts[2].split(",") if r.strip()]
        if not rewards:
            return await ctx.send(embed=error_embed("No Rewards", "List at least 1 comma-separated reward."))
        desc = parts[3] if len(parts) > 3 else ""
        bid = await db.add_mystery_box(ctx.guild.id, name, price, rewards, desc)
        await send_bot_log(self.bot, ctx.guild, "shop", f"Mystery Box Created • #{bid} {name}", f"Price: `${price:.2f}` • {len(rewards)} possible rewards", actor=ctx.author)
        await ctx.send(embed=success_embed("Mystery Box Created", f"🎁 **#{bid} {name}** (`${price:.2f}`) created with `{len(rewards)}` possible drops!"))

    @mysterybox_group.command(name="open", aliases=["buy", "roll"], help="Open a Mystery Box using your USD Store Credit! E.g. $mysterybox open 1")
    async def mysterybox_open(self, ctx: commands.Context, box_id: int):
        boxes = await db.get_mystery_boxes(ctx.guild.id)
        box = next((b for b in boxes if int(b["id"]) == box_id), None)
        if not box:
            return await ctx.send(embed=error_embed("Not Found", f"No Mystery Box with ID `#{box_id}`."))
        price = float(box["price_usd"])
        bal = await db.get_store_credit(ctx.guild.id, ctx.author.id)
        if bal < price:
            return await ctx.send(embed=error_embed(
                "Insufficient Store Credit",
                f"Opening **{box['name']}** costs `${price:.2f}` Store Credit, and you have `${bal:.2f}`.\n"
                f"Redeem a `$giftcard redeem <CODE>` or ask staff to top up credit!",
            ))
        await db.add_store_credit(ctx.guild.id, ctx.author.id, -price)
        prize = random.choice(box.get("rewards") or ["Mystery Prize"])
        order = await db.create_shop_order(
            guild_id=ctx.guild.id,
            user_id=ctx.author.id,
            product_name=f"Mystery Box ({box['name']}): {prize}",
            quantity=1,
            total_usd=price,
            total_ltc=0.0,
            payment_method="Store Credit",
            ltc_address="STORE_CREDIT",
            ticket_channel_id=ctx.channel.id,
        )
        await db.complete_order(order["order_id"], staff_id=0, txid="STORE_CREDIT")
        await sync_member_loyalty_role(ctx.guild, ctx.author.id)
        await send_bot_log(
            self.bot, ctx.guild, "shop", f"Mystery Box Opened • {box['name']}",
            f"{ctx.author.mention} won **{prize}** (Order `{order['order_id']}`)!", actor=ctx.author,
        )
        await ctx.send(embed=success_embed(
            f"🎁 {box['name']} Opened!",
            f"🎉 Congratulations {ctx.author.mention}!\n\n"
            f"✨ **You Unboxed:** **`{prize}`**\n"
            f"🧾 **Receipt ID:** `{order['receipt_id']}`\n"
            f"💳 **Paid:** `${price:.2f}` Store Credit\n"
            f"*Show this receipt to staff or check stock delivery if digital!*",
        ))

    @mysterybox_group.command(name="remove", aliases=["del"], help="Admin: delete a Mystery Box by ID.")
    @commands.has_permissions(administrator=True)
    async def mysterybox_remove(self, ctx: commands.Context, box_id: int):
        ok = await db.remove_mystery_box(ctx.guild.id, box_id)
        await ctx.send(embed=success_embed("Removed", f"Deleted Mystery Box `#{box_id}`.") if ok else error_embed("Not Found", f"No box with ID `#{box_id}`."))

    # ==========================================
    # 5. REFERRALS ($referral)
    # ==========================================
    @commands.group(name="referral", aliases=["ref", "refer"], invoke_without_command=True, help="View your referral stats or link who invited you ($referral claim @user).")
    async def referral_group(self, ctx: commands.Context, member: Optional[discord.Member] = None):
        target = member or ctx.author
        stats = await db.get_referral_stats(ctx.guild.id, target.id)
        embed = standard_embed(
            title=f"🤝 Referral Program • {target.display_name}",
            description=(
                f"👥 **Members Referred:** `{stats['total_referred']}`\n\n"
                f"**How it works:**\n"
                f"• Friends run `$referral claim {target.mention}`!\n"
                f"• Track your invites right here & unlock bonus VIP appreciation!"
            ),
            color=0x5865F2,
            thumbnail=target.display_avatar.url,
        )
        await ctx.send(embed=embed)

    @referral_group.command(name="claim", aliases=["use", "set"], help="Credit a friend who referred you to the shop! E.g. $referral claim @friend")
    async def referral_claim(self, ctx: commands.Context, inviter: discord.Member):
        if inviter.bot:
            return await ctx.send(embed=error_embed("Invalid Inviter", "You cannot be referred by a bot."))
        ok, msg = await db.register_referral(ctx.guild.id, ctx.author.id, inviter.id)
        if not ok:
            return await ctx.send(embed=error_embed("Referral Not Recorded", msg))
        await send_bot_log(self.bot, ctx.guild, "shop", "New Shop Referral", f"{ctx.author.mention} was referred by {inviter.mention}.", actor=ctx.author)
        await ctx.send(embed=success_embed("Referral Linked!", msg))

    # ==========================================
    # 6. SHOP FAQS & RECENT ORDERS ($shopfaq, $recentorders)
    # ==========================================
    @commands.group(name="shopfaq", aliases=["faq", "storefaq"], invoke_without_command=True, help="Interactive Shop FAQ selector for instant answers.")
    async def shopfaq_group(self, ctx: commands.Context):
        faqs = await db.get_shop_faqs(ctx.guild.id)
        if not faqs:
            return await ctx.send(embed=info_embed(
                "❓ Shop Frequently Asked Questions",
                "**• How do I buy?** Run `$shop` or open a ticket on `$shoppanel`.\n"
                "**• What payment methods are accepted?** Run `$payment` or pay with `$storecredit`.\n"
                "**• Can I use discounts?** Yes! Redeem coupons with `$redeem <CODE>`, catch `$flashsale` drops, and unlock `$loyalty` VIP tiers!\n\n"
                "*Admins can add custom Q&As using `$shopfaq add <Question> | <Answer>`.*",
            ))
        lines = [f"**#{f['id']} • {f['question']}**" for f in faqs[:10]]
        embed = standard_embed(
            title=f"❓ {ctx.guild.name} • Shop FAQ Center",
            description="Select any question from the dropdown below to view the full answer:\n\n" + "\n".join(lines),
            color=0x5865F2,
        )
        await ctx.send(embed=embed, view=ShopFaqView(faqs))

    @shopfaq_group.command(name="add", help="Admin: add an interactive Shop FAQ. E.g. $shopfaq add Delivery time? | Instant via stock bot!")
    @commands.has_permissions(administrator=True)
    async def shopfaq_add(self, ctx: commands.Context, *, qa: str):
        if "|" not in qa:
            return await ctx.send(embed=error_embed("Invalid Format", "Format: `$shopfaq add <Question> | <Answer>`"))
        q, a = [x.strip() for x in qa.split("|", 1)]
        fid = await db.add_shop_faq(ctx.guild.id, q, a)
        await ctx.send(embed=success_embed("FAQ Added", f"**#{fid} • {q}**\n└ {a}"))

    @shopfaq_group.command(name="remove", aliases=["del"], help="Admin: remove a FAQ by ID.")
    @commands.has_permissions(administrator=True)
    async def shopfaq_remove(self, ctx: commands.Context, faq_id: int):
        ok = await db.remove_shop_faq(ctx.guild.id, faq_id)
        await ctx.send(embed=success_embed("FAQ Removed", f"Deleted FAQ `#{faq_id}`.") if ok else error_embed("Not Found", f"No FAQ with ID `#{faq_id}`."))

    @commands.command(name="recentorders", aliases=["liveorders", "proofs"], help="View recent verified completed orders in this store.")
    async def recent_orders_cmd(self, ctx: commands.Context):
        completed = await db.get_guild_orders(ctx.guild.id, limit=10, status="completed")
        if not completed:
            return await ctx.send(embed=info_embed("Recent Completed Orders", "No completed orders recorded yet."))
        lines = [
            f"✅ **{o['product_name']}** (x{o['quantity']}) — `${o['total_usd']:.2f}` • Receipt `{o['receipt_id']}`"
            for o in completed[:10]
        ]
        await ctx.send(embed=standard_embed(
            title=f"🧾 {ctx.guild.name} • Live Verified Sales Feed",
            description="\n".join(lines),
            color=0x2ECC71,
        ))


async def setup(bot: commands.Bot):
    await bot.add_cog(ShopPro(bot))
