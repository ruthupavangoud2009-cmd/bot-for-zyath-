import discord
from discord.ext import commands
from typing import Optional, List, Dict, Any
from utils.embeds import standard_embed, success_embed, error_embed, info_embed, warning_embed
from utils.database import db
from utils.bot_logger import send_bot_log
from cogs.tickets import TicketControlsView
from utils.ticket_creator import create_safe_ticket_channel

class ShopItemSelect(discord.ui.Select):
    def __init__(self, items: list):
        options = []
        for item in items[:25]:
            options.append(discord.SelectOption(
                label=f"{item['name'][:25]} - {item['price']}",
                description=f"[{item['category']}] {item['description'][:50]}" if item['description'] else f"Category: {item['category']}",
                value=str(item['id']),
                emoji="🛒"
            ))

        super().__init__(
            placeholder="🛒 Select an item to purchase / order...",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        item_id = int(self.values[0])
        item = await db.get_shop_item(item_id)
        if not item:
            return await interaction.response.send_message(embed=error_embed("Not Found", "Item no longer exists in shop."), ephemeral=True)

        guild = interaction.guild
        user = interaction.user

        settings = await db.get_guild_settings(guild.id)
        parent_cat_id = settings.get("ticket_category_id")
        parent_cat = guild.get_channel(parent_cat_id) if parent_cat_id else None

        staff_role_id = settings.get("ticket_staff_role_id")
        staff_role = guild.get_role(staff_role_id) if staff_role_id else None

        # Create private order ticket channel
        clean_user = user.name.lower().replace(" ", "-")
        channel_name = f"order-{clean_user}"

        try:
            order_channel = await create_safe_ticket_channel(
                guild=guild,
                user=user,
                channel_name=channel_name,
                category=parent_cat,
                staff_role=staff_role,
                topic=f"Order Ticket for {user.name} | Product: {item['name']} ({item['price']})"
            )
        except Exception as e:
            return await interaction.response.send_message(embed=error_embed("Error", f"Failed to create order ticket: {str(e)}"), ephemeral=True)

        await db.create_ticket_record(guild.id, order_channel.id, user.id, f"Shop Order: {item['name']}")

        await interaction.response.send_message(
            embed=success_embed("Order Ticket Created", f"Your order ticket for **{item['name']}** has been opened at {order_channel.mention}!"),
            ephemeral=True
        )

        pings = user.mention
        if staff_role:
            pings += f" | {staff_role.mention}"

        order_embed = standard_embed(
            title=f"🛒 Purchase Order: {item['name']}",
            description=(
                f"Thank you for your order {user.mention}!\n\n"
                f"**Product:** `{item['name']}`\n"
                f"**Price:** `{item['price']}`\n"
                f"**Category:** `{item['category']}`\n"
                f"**Details:**\n```{item['description'] or 'No extra description provided.'}```\n"
                f"Support staff will provide payment information and fulfill your order here."
            ),
            thumbnail=user.display_avatar.url
        )
        await order_channel.send(content=pings, embed=order_embed, view=TicketControlsView())
        await send_bot_log(
            interaction.client,
            guild,
            "shop",
            f"Shop Ticket Opened • #{item['id']} {item['name']}",
            f"{user.mention} opened an order ticket {order_channel.mention} for **{item['name']}** (`{item['price']}`).",
            actor=user,
        )

class AddPaymentModal(discord.ui.Modal, title="Add Payment Gateway"):
    method_name = discord.ui.TextInput(
        label="Method Name",
        placeholder="e.g. Litecoin (LTC), PayPal, CashApp",
        required=True
    )
    address = discord.ui.TextInput(
        label="Wallet Address / Payment Info",
        placeholder="e.g. ltc1q9k9... or billing@paypal.com",
        required=True
    )
    note = discord.ui.TextInput(
        label="Note / Memo (Optional)",
        placeholder="e.g. 1 confirmation required, F&F only",
        required=False
    )

    def __init__(self, guild_id: int):
        super().__init__()
        self.guild_id = guild_id

    async def on_submit(self, interaction: discord.Interaction):
        mid = await db.add_payment_method(
            self.guild_id,
            self.method_name.value.strip(),
            self.address.value.strip(),
            self.note.value.strip() if self.note.value else ""
        )
        embed = success_embed(
            "Payment Gateway Added",
            f"**ID:** `#{mid}`\n"
            f"**Method:** `{self.method_name.value.strip()}`\n"
            f"**Address:** `{self.address.value.strip()}`\n"
            f"**Note:** {self.note.value.strip() or 'None'}\n\n"
            f"Run `$payment` to view your updated payment gateways."
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

class PaymentDeleteSelect(discord.ui.Select):
    def __init__(self, methods: list, guild_id: int):
        self.guild_id = guild_id
        options = []
        for m in methods[:25]:
            note = f" | {m['note']}" if m.get('note') else ""
            desc = (f"{m['address'][:40]}..." if len(m['address']) > 40 else m['address']) + note
            options.append(discord.SelectOption(
                label=f"#{m['id']} • {m['method_name'][:25]}",
                description=desc[:100],
                value=str(m['id']),
                emoji="🗑️"
            ))
        super().__init__(
            placeholder="🗑️ Select a payment method to delete...",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message(embed=error_embed("Unauthorized", "Only administrators can remove payment methods."), ephemeral=True)

        target_id = int(self.values[0])
        removed = await db.remove_payment_method(self.guild_id, target_id)
        if removed:
            await interaction.response.send_message(
                embed=success_embed("Payment Method Removed", f"Successfully deleted payment method `#{target_id}` from the shop."),
                ephemeral=True
            )
            try:
                methods_left = await db.get_payment_methods(self.guild_id)
                if methods_left:
                    new_desc = (
                        "> Choose a payment method from the dropdown below to remove it immediately,\n"
                        "> or run `$delpayment <ID or Name>` directly.\n\n"
                        "**Remaining Methods in Shop:**\n" +
                        "\n".join([f"• **#{m['id']}** — `{m['method_name']}` (`{m['address'][:25]}...`)" for m in methods_left])
                    )
                    new_embed = standard_embed(title="🗑️ Select Payment Method to Remove", description=new_desc, color=0xED4245)
                    await interaction.message.edit(embed=new_embed, view=PaymentDeleteView(methods_left, self.guild_id))
                else:
                    await interaction.message.edit(embed=info_embed("Payment Methods", "All payment methods have been removed."), view=None)
            except Exception:
                pass
        else:
            await interaction.response.send_message(embed=error_embed("Not Found", "That payment method was already deleted."), ephemeral=True)

class PaymentDeleteView(discord.ui.View):
    def __init__(self, methods: list, guild_id: int):
        super().__init__(timeout=180)
        self.add_item(PaymentDeleteSelect(methods, guild_id))

class PaymentAdminControlsView(discord.ui.View):
    def __init__(self, methods: list, guild_id: int):
        super().__init__(timeout=180)
        self.methods = methods
        self.guild_id = guild_id

    @discord.ui.button(label="Add Payment Method", style=discord.ButtonStyle.success, emoji="➕")
    async def add_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("Only Administrators can add payment methods.", ephemeral=True)
        await interaction.response.send_modal(AddPaymentModal(self.guild_id))

    @discord.ui.button(label="Delete Payment Method", style=discord.ButtonStyle.danger, emoji="🗑️")
    async def del_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("Only Administrators can delete payment methods.", ephemeral=True)
        curr_methods = await db.get_payment_methods(self.guild_id)
        if not curr_methods:
            return await interaction.response.send_message(embed=info_embed("No Payment Methods", "No payment methods configured yet."), ephemeral=True)
        view = PaymentDeleteView(curr_methods, self.guild_id)
        embed = standard_embed(
            title="🗑️ Select Payment Method to Delete",
            description=(
                "> Choose a payment method from the dropdown below to delete it from the storefront,\n"
                "> or run `$delpayment <ID or Name>` directly.\n\n"
                "**Active Methods:**\n" +
                "\n".join([f"• **#{m['id']}** — `{m['method_name']}`" for m in curr_methods])
            ),
            color=0xED4245
        )
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

class ShopQuickButtons(discord.ui.View):
    def __init__(self, guild_id: int):
        super().__init__(timeout=180)
        self.guild_id = guild_id

    @discord.ui.button(label="Payment Methods", style=discord.ButtonStyle.secondary, emoji="💳")
    async def pay_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        target_gid = self.guild_id or interaction.guild_id
        methods = await db.get_payment_methods(target_gid)
        if not methods:
            return await interaction.response.send_message(embed=info_embed("Payment Gateways", "No payment methods configured yet.\n*Admins can add methods using `$setpayment`.*"), ephemeral=True)
        embed = standard_embed(
            title=f"💳 {interaction.guild.name} • Official Payment Gateways",
            description=(
                "> Send funds only to the verified addresses below. Confirm tx ID in ticket.\n\n"
                "💡 **Admin Quick Guide:**\n"
                "• **Add:** `$setpayment <Name> | <Address> | [Note]`\n"
                "• **Delete:** `$delpayment <ID or Name>` (e.g. `$delpayment 1` or `$delpayment LTC`)\n"
            ),
            color=0x2ECC71
        )
        for m in methods:
            note_str = f"\n└ ℹ️ *{m['note']}*" if m.get('note') else ""
            embed.add_field(
                name=f"💳 #{m['id']} • {m['method_name']}",
                value=f"```{m['address']}```{note_str}",
                inline=False
            )
        embed.set_footer(text="Kyoka Financial Security • Verified Addresses")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Terms of Service", style=discord.ButtonStyle.secondary, emoji="📜")
    async def tos_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        target_gid = self.guild_id or interaction.guild_id
        tos_text = await db.get_shop_tos(target_gid)
        if not tos_text:
            tos_text = (
                "**1. General Policy:** All sales are final once delivered unless specified otherwise.\n"
                "**2. Warranty & Proof:** Replacements are provided within warranty period with valid unedited proof.\n"
                "**3. Payment Verification:** Only send payments to official addresses in `$payment`.\n"
                "**4. Scams & Chargebacks:** Chargebacks result in a permanent ban & universal blacklist."
            )
        embed = standard_embed(
            title=f"📜 {interaction.guild.name} • Storefront Terms & Warranty",
            description=tos_text,
            color=0xFEE75C
        )
        embed.set_footer(text="By ordering from our store, you agree to these terms.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Reputation & Vouches", style=discord.ButtonStyle.secondary, emoji="⭐")
    async def vouch_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        target_gid = self.guild_id or interaction.guild_id
        stats = await db.get_server_vouch_stats(target_gid)
        total = stats.get("total", 0)
        avg = stats.get("avg_rating", 0.0)
        embed = standard_embed(
            title=f"⭐ {interaction.guild.name} • Verified Community Reputation",
            description=(
                f"> **Total Vouches Recorded:** `{total}`\n"
                f"> **Customer Satisfaction Rating:** `⭐ {avg}/5.0`\n"
                f"> **Reputation Index:** ▰▰▰▰▰▰▰▰▰▰ `100% Verified`\n\n"
                f"Type `$vouchlb` to see our top trusted sellers or `$vouches @user` to inspect any member."
            ),
            color=0xFEE75C
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

async def _parse_price(price_str: str) -> float:
    cleaned = str(price_str or "0").replace("$", "").replace("USD", "").replace(",", "").strip()
    try:
        return float(cleaned)
    except Exception:
        return 0.0


def build_shop_catalog_embed(
    guild: discord.Guild,
    items: list,
    stock_counts: Dict[str, int],
    page: int = 0,
    per_page: int = 6,
    filter_label: Optional[str] = None,
    shop_name: str = "Official Marketplace",
    flash_sale: Optional[Dict[str, Any]] = None,
) -> discord.Embed:
    total_pages = max(1, (len(items) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    start = page * per_page
    chunk = items[start : start + per_page]

    header = f"🔍 Filter: `{filter_label}` • " if filter_label else ""
    sale_banner = (
        f"\n🔥 **{flash_sale.get('label', 'FLASH SALE')}: `{flash_sale['percent']}% OFF` ALL ITEMS** • Ends <t:{int(flash_sale['ends_at'])}:R>!\n"
        if flash_sale
        else ""
    )
    embed = standard_embed(
        title=f"🛍️ {guild.name} • {shop_name}",
        description=(
            f"> Select any item from the dropdown below to open a private order ticket,\n"
            f"> or search, add items to your cart, and browse bundles below.{sale_banner}\n\n"
            f"⚡ **{header}Catalog ({len(items)} Items • Page {page + 1}/{total_pages}):**\n"
        ),
        color=0xED4245 if flash_sale else 0x2B2D31,
    )
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)

    for item in chunk:
        desc = item.get("description") or "Instant delivery upon ticket confirmation."
        stock_qty = stock_counts.get(item["name"], 0)
        if stock_qty > 3:
            stock_badge = f"🟢 **{stock_qty} In Stock**"
        elif stock_qty > 0:
            stock_badge = f"🟡 **Low Stock ({stock_qty} left)**"
        else:
            stock_badge = "♾️ **Available (Ticket Delivery)**"

        embed.add_field(
            name=f"📦 #{item['id']} • {item['name']} — `{item['price']}`",
            value=f"└ 🏷️ `{item['category']}` • {stock_badge}\n└ *{desc}*",
            inline=False,
        )

    embed.set_footer(text=f"Page {page + 1}/{total_pages} • Use buttons below to Search, View Cart, Wishlist & Bundles")
    return embed


class ShopSearchModal(discord.ui.Modal, title="🔍 Search Shop Products"):
    query = discord.ui.TextInput(
        label="Product Name, Category, or Keyword",
        placeholder="e.g. Nitro, Boost, Accounts, Spotify",
        required=True,
        max_length=60,
    )

    def __init__(self, shop_view: "ShopView"):
        super().__init__()
        self.shop_view = shop_view

    async def on_submit(self, interaction: discord.Interaction):
        q = self.query.value.strip()
        results = await db.search_shop_items(self.shop_view.guild_id, q)
        if not results:
            return await interaction.response.send_message(
                embed=info_embed("No Matches", f"No shop products matched `{q}`."),
                ephemeral=True,
            )
        new_view = await ShopView.create(results, self.shop_view.guild_id, filter_label=q)
        embed = build_shop_catalog_embed(
            interaction.guild,
            results,
            new_view.stock_counts,
            page=0,
            filter_label=q,
            shop_name=new_view.shop_name,
        )
        await interaction.response.edit_message(embed=embed, view=new_view)


class QuickCartModal(discord.ui.Modal, title="🛒 Add Item to Cart"):
    item_id = discord.ui.TextInput(label="Item ID (#)", placeholder="e.g. 1", required=True, max_length=10)
    quantity = discord.ui.TextInput(label="Quantity", default="1", required=True, max_length=4)

    def __init__(self, guild_id: int):
        super().__init__()
        self.guild_id = guild_id

    async def on_submit(self, interaction: discord.Interaction):
        if not self.item_id.value.strip().isdigit():
            return await interaction.response.send_message(embed=error_embed("Invalid ID", "Please enter a numeric Item ID."), ephemeral=True)
        iid = int(self.item_id.value.strip())
        qty = int(self.quantity.value.strip()) if self.quantity.value.strip().isdigit() else 1
        qty = max(1, min(qty, 50))
        item = await db.get_shop_item(iid)
        if not item or int(item["guild_id"]) != int(self.guild_id):
            return await interaction.response.send_message(embed=error_embed("Not Found", f"No product found with ID `#{iid}`."), ephemeral=True)
        await db.add_to_cart(self.guild_id, interaction.user.id, iid, qty)
        await interaction.response.send_message(
            embed=success_embed("Added to Cart", f"Added `{qty}x` **{item['name']}** (`{item['price']}`) to your cart.\nRun `$cart checkout` when ready!"),
            ephemeral=True,
        )


class QuickWishlistModal(discord.ui.Modal, title="❤️ Save Item to Wishlist"):
    item_id = discord.ui.TextInput(label="Item ID (#)", placeholder="e.g. 1", required=True, max_length=10)

    def __init__(self, guild_id: int):
        super().__init__()
        self.guild_id = guild_id

    async def on_submit(self, interaction: discord.Interaction):
        if not self.item_id.value.strip().isdigit():
            return await interaction.response.send_message(embed=error_embed("Invalid ID", "Please enter a numeric Item ID."), ephemeral=True)
        iid = int(self.item_id.value.strip())
        item = await db.get_shop_item(iid)
        if not item or int(item["guild_id"]) != int(self.guild_id):
            return await interaction.response.send_message(embed=error_embed("Not Found", f"No product found with ID `#{iid}`."), ephemeral=True)
        await db.add_to_wishlist(self.guild_id, interaction.user.id, iid)
        await interaction.response.send_message(
            embed=success_embed("Saved to Wishlist", f"❤️ Added **{item['name']}** (`#{iid}`) to your wishlist!\nRun `$wishlist` anytime to view it."),
            ephemeral=True,
        )


class CartActionView(discord.ui.View):
    def __init__(self, guild_id: int):
        super().__init__(timeout=120)
        self.guild_id = guild_id

    @discord.ui.button(label="Add Item by ID", style=discord.ButtonStyle.primary, emoji="➕")
    async def add_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(QuickCartModal(self.guild_id))

    @discord.ui.button(label="Clear Cart", style=discord.ButtonStyle.danger, emoji="🗑️")
    async def clear_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await db.clear_cart(self.guild_id, interaction.user.id)
        await interaction.response.send_message(embed=info_embed("Cart Cleared", "Your shopping cart is now empty."), ephemeral=True)


class WishlistActionView(discord.ui.View):
    def __init__(self, guild_id: int):
        super().__init__(timeout=120)
        self.guild_id = guild_id

    @discord.ui.button(label="Add Item by ID", style=discord.ButtonStyle.primary, emoji="❤️")
    async def add_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(QuickWishlistModal(self.guild_id))

    @discord.ui.button(label="Clear Wishlist", style=discord.ButtonStyle.danger, emoji="🗑️")
    async def clear_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await db.clear_wishlist(self.guild_id, interaction.user.id)
        await interaction.response.send_message(embed=info_embed("Wishlist Cleared", "Your wishlist has been cleared."), ephemeral=True)


class ShopView(discord.ui.View):
    def __init__(
        self,
        items: list,
        guild_id: int = None,
        *,
        page: int = 0,
        per_page: int = 6,
        stock_counts: Optional[Dict[str, int]] = None,
        filter_label: Optional[str] = None,
        shop_name: str = "Official Marketplace",
    ):
        super().__init__(timeout=180)
        self.all_items = items or []
        self.guild_id = guild_id or (items[0].get("guild_id") if (items and isinstance(items[0], dict)) else None)
        self.per_page = per_page
        self.total_pages = max(1, (len(self.all_items) + per_page - 1) // per_page)
        self.page = max(0, min(page, self.total_pages - 1))
        self.stock_counts = stock_counts or {}
        self.filter_label = filter_label
        self.shop_name = shop_name

        start = self.page * self.per_page
        page_items = self.all_items[start : start + self.per_page]
        if page_items:
            sel = ShopItemSelect(page_items)
            sel.row = 0
            self.add_item(sel)

        self.prev_btn.disabled = self.page <= 0
        self.next_btn.disabled = self.page >= self.total_pages - 1

    @classmethod
    async def create(cls, items: list, guild_id: int, page: int = 0, filter_label: Optional[str] = None) -> "ShopView":
        stock_counts = await db.get_stock_counts(guild_id)
        cfg = await db.get_shop_config(guild_id)
        return cls(
            items,
            guild_id,
            page=page,
            stock_counts=stock_counts,
            filter_label=filter_label,
            shop_name=cfg.get("shop_name", "Official Marketplace"),
        )

    @discord.ui.button(label="Prev", style=discord.ButtonStyle.secondary, emoji="◀️", row=1)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        new_view = ShopView(
            self.all_items,
            self.guild_id,
            page=max(0, self.page - 1),
            per_page=self.per_page,
            stock_counts=self.stock_counts,
            filter_label=self.filter_label,
            shop_name=self.shop_name,
        )
        embed = build_shop_catalog_embed(
            interaction.guild,
            self.all_items,
            self.stock_counts,
            page=new_view.page,
            per_page=self.per_page,
            filter_label=self.filter_label,
            shop_name=self.shop_name,
        )
        await interaction.response.edit_message(embed=embed, view=new_view)

    @discord.ui.button(label="Next", style=discord.ButtonStyle.secondary, emoji="▶️", row=1)
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        new_view = ShopView(
            self.all_items,
            self.guild_id,
            page=min(self.total_pages - 1, self.page + 1),
            per_page=self.per_page,
            stock_counts=self.stock_counts,
            filter_label=self.filter_label,
            shop_name=self.shop_name,
        )
        embed = build_shop_catalog_embed(
            interaction.guild,
            self.all_items,
            self.stock_counts,
            page=new_view.page,
            per_page=self.per_page,
            filter_label=self.filter_label,
            shop_name=self.shop_name,
        )
        await interaction.response.edit_message(embed=embed, view=new_view)

    @discord.ui.button(label="Search", style=discord.ButtonStyle.primary, emoji="🔍", row=1)
    async def search_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(ShopSearchModal(self))

    @discord.ui.button(label="Cart", style=discord.ButtonStyle.secondary, emoji="🛒", row=1)
    async def cart_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        target_gid = self.guild_id or interaction.guild_id
        cart_items = await db.get_cart(target_gid, interaction.user.id)
        coupon = await db.get_active_coupon(target_gid, interaction.user.id)
        if not cart_items:
            return await interaction.response.send_message(
                embed=info_embed("Shopping Cart", "Your cart is currently empty.\nClick **Add Item by ID** or run `$cart add <Item ID>`."),
                view=CartActionView(target_gid),
                ephemeral=True,
            )
        lines = []
        total = 0.0
        for ci in cart_items:
            p = await _parse_price(ci["price"])
            sub = p * ci["quantity"]
            total += sub
            lines.append(f"• `#{ci['item_id']}` **{ci['name']}** (x{ci['quantity']}) — `${sub:.2f}`")
        discount_line = ""
        if coupon:
            pct = float(coupon["discount_percent"])
            final_total = round(total * (1.0 - pct / 100.0), 2)
            discount_line = f"\n🎟️ **Coupon `{coupon['code']}` ({pct}% OFF):** `${final_total:.2f} USD`"
        desc = "\n".join(lines) + f"\n\n💵 **Subtotal:** `${total:.2f} USD`{discount_line}\n*Run `$cart checkout` to complete your order!*"
        await interaction.response.send_message(
            embed=standard_embed(title=f"🛒 {interaction.user.display_name}'s Cart", description=desc, color=0x2ECC71),
            view=CartActionView(target_gid),
            ephemeral=True,
        )

    @discord.ui.button(label="Wishlist", style=discord.ButtonStyle.secondary, emoji="❤️", row=1)
    async def wishlist_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        target_gid = self.guild_id or interaction.guild_id
        w_items = await db.get_wishlist(target_gid, interaction.user.id)
        if not w_items:
            return await interaction.response.send_message(
                embed=info_embed("Your Wishlist", "No saved items yet.\nClick **Add Item by ID** or use `$wishlist add <ID>`."),
                view=WishlistActionView(target_gid),
                ephemeral=True,
            )
        lines = [f"• `#{w['item_id']}` **{w['name']}** — `{w['price']}` (`{w['category']}`)" for w in w_items[:15]]
        await interaction.response.send_message(
            embed=standard_embed(title=f"❤️ {interaction.user.display_name}'s Wishlist", description="\n".join(lines), color=0xE91E63),
            view=WishlistActionView(target_gid),
            ephemeral=True,
        )

    @discord.ui.button(label="Bundles", style=discord.ButtonStyle.success, emoji="🎁", row=2)
    async def bundles_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        target_gid = self.guild_id or interaction.guild_id
        bundles = await db.get_shop_bundles(target_gid)
        if not bundles:
            return await interaction.response.send_message(
                embed=info_embed("Combo Bundles", "No bundles created yet.\n*Admins can create combo deals using `$bundle add <Name> | <Price> | <Items> | [Note]`.*"),
                ephemeral=True,
            )
        embed = standard_embed(title=f"🎁 {interaction.guild.name} • Special Combo Bundles", color=0x2ECC71)
        for b in bundles[:10]:
            note = f"\n🔥 *{b['discount_note']}*" if b.get("discount_note") else ""
            embed.add_field(
                name=f"#{b['id']} • {b['name']} — `{b['price']}`",
                value=f"📦 **Includes:** {b['items_summary']}{note}",
                inline=False,
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Payment Methods", style=discord.ButtonStyle.secondary, emoji="💳", row=2)
    async def pay_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        target_gid = self.guild_id or interaction.guild_id
        methods = await db.get_payment_methods(target_gid)
        if not methods:
            return await interaction.response.send_message(embed=info_embed("Payment Gateways", "No payment methods configured yet.\n*Admins can add methods using `$setpayment`.*"), ephemeral=True)
        embed = standard_embed(
            title=f"💳 {interaction.guild.name} • Official Payment Gateways",
            description=(
                "> Send funds only to the verified addresses below. Confirm transaction in ticket.\n\n"
                "💡 **Admin Quick Guide:**\n"
                "• **Add:** `$setpayment <Name> | <Address> | [Note]`\n"
                "• **Delete:** `$delpayment <ID or Name>` (e.g. `$delpayment 1` or `$delpayment LTC`)\n"
            ),
            color=0x2ECC71
        )
        for m in methods:
            note_str = f"\n└ ℹ️ *{m['note']}*" if m.get('note') else ""
            embed.add_field(
                name=f"💳 #{m['id']} • {m['method_name']}",
                value=f"```{m['address']}```{note_str}",
                inline=False
            )
        embed.set_footer(text="Kyoka Financial Security • Verified Addresses")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Terms of Service", style=discord.ButtonStyle.secondary, emoji="📜", row=2)
    async def tos_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        tos_text = await db.get_shop_tos(self.guild_id)
        if not tos_text:
            tos_text = (
                "**1. General Policy:** All sales are final once delivered unless specified otherwise.\n"
                "**2. Warranty & Proof:** Replacements are provided within warranty period with valid unedited proof.\n"
                "**3. Payment Verification:** Only send payments to official addresses in `$payment`.\n"
                "**4. Scams & Chargebacks:** Chargebacks result in a permanent ban & universal blacklist."
            )
        embed = standard_embed(
            title=f"📜 {interaction.guild.name} • Storefront Terms & Warranty",
            description=tos_text,
            color=0xFEE75C
        )
        embed.set_footer(text="By ordering from our store, you automatically agree to these terms.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Reputation", style=discord.ButtonStyle.secondary, emoji="⭐", row=2)
    async def vouch_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        stats = await db.get_server_vouch_stats(self.guild_id)
        total = stats.get("total", 0)
        avg = stats.get("avg_rating", 0.0)
        embed = standard_embed(
            title=f"⭐ {interaction.guild.name} • Verified Community Reputation",
            description=(
                f"> **Total Vouches Recorded:** `{total}`\n"
                f"> **Customer Satisfaction Rating:** `⭐ {avg}/5.0`\n"
                f"> **Reputation Index:** ▰▰▰▰▰▰▰▰▰▰ `100% Verified`\n\n"
                f"Type `$vouchlb` to see our top trusted sellers or `$vouches @user` to inspect any member."
            ),
            color=0xFEE75C
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class EditShopItemModal(discord.ui.Modal, title="✏️ Edit Shop Product"):
    def __init__(self, item: Dict[str, Any]):
        super().__init__()
        self.item = item
        self.name_input = discord.ui.TextInput(label="Product Name", default=str(item["name"])[:100], required=True)
        self.price_input = discord.ui.TextInput(label="Price (e.g. $5.00)", default=str(item["price"])[:50], required=True)
        self.cat_input = discord.ui.TextInput(label="Category", default=str(item.get("category") or "General")[:50], required=True)
        self.desc_input = discord.ui.TextInput(
            label="Description",
            style=discord.TextStyle.paragraph,
            default=str(item.get("description") or "")[:400],
            required=False,
        )
        self.add_item(self.name_input)
        self.add_item(self.price_input)
        self.add_item(self.cat_input)
        self.add_item(self.desc_input)

    async def on_submit(self, interaction: discord.Interaction):
        ok = await db.update_shop_item(
            interaction.guild_id,
            self.item["id"],
            name=self.name_input.value.strip(),
            price=self.price_input.value.strip(),
            category=self.cat_input.value.strip(),
            description=self.desc_input.value.strip(),
        )
        if not ok:
            return await interaction.response.send_message(embed=error_embed("Update Failed", "Product not found."), ephemeral=True)
        await send_bot_log(
            interaction.client,
            interaction.guild,
            "shop",
            f"Product Edited • #{self.item['id']}",
            f"**{self.name_input.value.strip()}** updated to `{self.price_input.value.strip()}` (`{self.cat_input.value.strip()}`).",
            actor=interaction.user,
        )
        await interaction.response.send_message(
            embed=success_embed(
                "Product Updated",
                f"**#{self.item['id']} {self.name_input.value.strip()}** is now `{self.price_input.value.strip()}` in `{self.cat_input.value.strip()}`.",
            ),
            ephemeral=True,
        )


class ShopEditLauncherView(discord.ui.View):
    def __init__(self, item: Dict[str, Any]):
        super().__init__(timeout=120)
        self.item = item

    @discord.ui.button(label="Open Product Editor", style=discord.ButtonStyle.primary, emoji="✏️")
    async def edit_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message(embed=error_embed("Unauthorized", "Administrator required."), ephemeral=True)
        await interaction.response.send_modal(EditShopItemModal(self.item))


class ShopSetupIdentityModal(discord.ui.Modal, title="⚙️ Shop Identity & Wallet"):
    def __init__(self, current_cfg: Dict[str, Any]):
        super().__init__()
        self.shop_name = discord.ui.TextInput(
            label="Storefront Name",
            default=str(current_cfg.get("shop_name") or "Kyoka Shop")[:80],
            required=True,
        )
        self.ltc_addr = discord.ui.TextInput(
            label="Receiving Litecoin (LTC) Address",
            default=str(current_cfg.get("ltc_address") or "")[:100],
            placeholder="ltc1q... or L... (leave blank to keep unchanged)",
            required=False,
        )
        self.add_item(self.shop_name)
        self.add_item(self.ltc_addr)

    async def on_submit(self, interaction: discord.Interaction):
        updates = {"shop_name": self.shop_name.value.strip()}
        addr = self.ltc_addr.value.strip()
        if addr:
            from utils.ltc_helper import is_valid_ltc_address
            if not is_valid_ltc_address(addr):
                return await interaction.response.send_message(embed=error_embed("Invalid LTC Address", f"`{addr}` is not a valid Litecoin address."), ephemeral=True)
            updates["ltc_address"] = addr
        await db.set_shop_config(interaction.guild_id, **updates)
        await send_bot_log(
            interaction.client,
            interaction.guild,
            "shop",
            "Shop Identity Updated",
            f"Shop settings updated via Setup Wizard by {interaction.user.mention}.",
            actor=interaction.user,
        )
        await interaction.response.send_message(
            embed=success_embed("Shop Updated", f"Storefront Name: **{updates['shop_name']}**\nLTC Wallet: `{updates.get('ltc_address', 'Unchanged')}`"),
            ephemeral=True,
        )


class ShopDealLogSelect(discord.ui.ChannelSelect):
    def __init__(self):
        super().__init__(placeholder="🧾 Pick Deal Logs Channel...", channel_types=[discord.ChannelType.text], row=0)

    async def callback(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("Administrator required.", ephemeral=True)
        ch = self.values[0]
        await db.set_shop_config(interaction.guild_id, deal_log_channel_id=ch.id)
        await interaction.response.send_message(embed=success_embed("Deal Log Channel Set", f"Completed deals will post to {ch.mention}."), ephemeral=True)


class ShopFeedbackChanSelect(discord.ui.ChannelSelect):
    def __init__(self):
        super().__init__(placeholder="⭐ Pick Customer Feedback Channel...", channel_types=[discord.ChannelType.text], row=1)

    async def callback(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("Administrator required.", ephemeral=True)
        ch = self.values[0]
        await db.set_shop_config(interaction.guild_id, feedback_channel_id=ch.id)
        await interaction.response.send_message(embed=success_embed("Feedback Channel Set", f"Reviews will post to {ch.mention}."), ephemeral=True)


class ShopCategorySelect(discord.ui.ChannelSelect):
    def __init__(self):
        super().__init__(placeholder="📁 Pick Purchase Tickets Category...", channel_types=[discord.ChannelType.category], row=2)

    async def callback(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("Administrator required.", ephemeral=True)
        cat = self.values[0]
        await db.set_shop_config(interaction.guild_id, purchase_category_id=cat.id)
        await interaction.response.send_message(embed=success_embed("Ticket Category Set", f"Order tickets will open under **{cat.name}**."), ephemeral=True)


class ShopStaffRoleSelect(discord.ui.RoleSelect):
    def __init__(self):
        super().__init__(placeholder="🛡️ Pick Shop Staff Role...", row=3)

    async def callback(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("Administrator required.", ephemeral=True)
        role = self.values[0]
        await db.set_shop_config(interaction.guild_id, staff_role_id=role.id)
        await interaction.response.send_message(embed=success_embed("Staff Role Set", f"Shop staff role set to {role.mention}."), ephemeral=True)


class ShopSetupWizardView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)
        self.add_item(ShopDealLogSelect())
        self.add_item(ShopFeedbackChanSelect())
        self.add_item(ShopCategorySelect())
        self.add_item(ShopStaffRoleSelect())

    @discord.ui.button(label="Edit Shop Name & LTC Address", style=discord.ButtonStyle.primary, emoji="⚙️", row=4)
    async def identity_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("Administrator required.", ephemeral=True)
        cfg = await db.get_shop_config(interaction.guild_id)
        await interaction.response.send_modal(ShopSetupIdentityModal(cfg))


class RestockBuyView(discord.ui.View):
    def __init__(self, item_name: str = "Restocked Item"):
        super().__init__(timeout=None)
        self.item_name = item_name

    @discord.ui.button(label="🛒 Open Ticket to Buy", style=discord.ButtonStyle.success, emoji="🛒", custom_id="restock_open_ticket_btn")
    async def buy_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        from cogs.tickets import CreateTicketModal
        await interaction.response.send_modal(CreateTicketModal("Buy / Order", interaction.guild_id, default_subject=f"Order: {self.item_name}"))

class Shop(commands.Cog):
    """Server storefront system with direct ticket ordering."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.bot.add_view(RestockBuyView())

    @commands.command(name="shop", aliases=["store"], help="View server shop catalog (supports category or search keyword). E.g. $shop or $shop nitro")
    async def view_shop(self, ctx: commands.Context, *, category_or_search: str = None):
        all_items = await db.get_shop_items(ctx.guild.id)
        categories = await db.get_shop_categories(ctx.guild.id)
        filter_label = None

        if category_or_search:
            q = category_or_search.strip()
            exact_cat = [i for i in all_items if (i.get("category") or "").lower() == q.lower()]
            items = exact_cat if exact_cat else await db.search_shop_items(ctx.guild.id, q)
            filter_label = q
        else:
            items = all_items

        if not items:
            cat_list = ", ".join([f"`{c}`" for c in categories]) if categories else "None"
            return await ctx.send(embed=info_embed(
                "Shop Catalog",
                f"No items currently matched{f' `{category_or_search}`' if category_or_search else ''}.\n\n"
                f"**Available Categories:** {cat_list}\n"
                f"*Admins can add items with `$shopadd`!*"
            ))

        view = await ShopView.create(items, ctx.guild.id, page=0, filter_label=filter_label)
        flash = await db.get_active_flash_sale(ctx.guild.id)
        embed = build_shop_catalog_embed(
            ctx.guild,
            items,
            view.stock_counts,
            page=0,
            filter_label=filter_label,
            shop_name=view.shop_name,
            flash_sale=flash,
        )
        await ctx.send(embed=embed, view=view)

    @commands.command(name="shopadd", help="Add an item to the shop. E.g. $shopadd Nitro 1 Month | $5.00 | Subscriptions | Instant delivery")
    @commands.has_permissions(administrator=True)
    async def shop_add(self, ctx: commands.Context, *, details: str):
        parts = [p.strip() for p in details.split("|")]
        if len(parts) < 2:
            return await ctx.send(embed=error_embed(
                "Invalid Format",
                "Format: `$shopadd <Name> | <Price> | [Category] | [Description]`\nExample: `$shopadd OG Account | $50 | Accounts | Full access with receipts`"
            ))

        name = parts[0]
        price = parts[1]
        category = parts[2] if len(parts) > 2 and parts[2] else "General"
        description = parts[3] if len(parts) > 3 and parts[3] else ""

        item_id = await db.add_shop_item(ctx.guild.id, name, price, category, description)
        await send_bot_log(
            self.bot, ctx.guild, "shop", f"Product Added • #{item_id} {name}",
            f"**Price:** `{price}` • **Category:** `{category}`", actor=ctx.author,
        )
        embed = success_embed(
            "Item Added to Shop",
            f"**Item ID:** `#{item_id}`\n**Name:** `{name}`\n**Price:** `{price}`\n**Category:** `{category}`\n**Description:** {description or 'None'}"
        )
        await ctx.send(embed=embed)

    @commands.command(
        name="shopedit",
        aliases=["editproduct"],
        help="Edit a shop product interactively or inline. E.g. $shopedit 1 or $shopedit 1 price $7.50",
    )
    @commands.has_permissions(administrator=True)
    async def shop_edit(self, ctx: commands.Context, item_id: int, field: Optional[str] = None, *, value: Optional[str] = None):
        item = await db.get_shop_item(item_id)
        if not item or int(item["guild_id"]) != ctx.guild.id:
            return await ctx.send(embed=error_embed("Item Not Found", f"No shop item found with ID `#{item_id}`."))

        if not field or not value:
            embed = standard_embed(
                title=f"✏️ Edit Product #{item['id']} • {item['name']}",
                description=(
                    f"• **Price:** `{item['price']}`\n"
                    f"• **Category:** `{item['category']}`\n"
                    f"• **Description:** {item.get('description') or '*None*'}\n\n"
                    f"Click **Open Product Editor** below, or type:\n"
                    f"`$shopedit {item_id} <name|price|category|description> <new value>`"
                ),
                color=0x5865F2,
            )
            return await ctx.send(embed=embed, view=ShopEditLauncherView(item))

        key = field.lower().strip()
        alias_map = {"title": "name", "cost": "price", "cat": "category", "desc": "description"}
        key = alias_map.get(key, key)
        if key not in {"name", "price", "category", "description"}:
            return await ctx.send(embed=error_embed("Invalid Field", "Valid fields: `name`, `price`, `category`, `description`."))

        await db.update_shop_item(ctx.guild.id, item_id, **{key: value.strip()})
        await send_bot_log(
            self.bot, ctx.guild, "shop", f"Product Updated • #{item_id}",
            f"Changed `{key}` -> `{value.strip()}` for **{item['name']}**.", actor=ctx.author,
        )
        await ctx.send(embed=success_embed("Product Updated", f"Updated `{key}` for product `#{item_id}` to `{value.strip()}`."))

    @commands.command(name="shopsetup", aliases=["setupstore", "storesetup"], help="Launch the interactive 1-click Shop Setup Wizard for admins.")
    @commands.has_permissions(administrator=True)
    async def shop_setup_cmd(self, ctx: commands.Context):
        cfg = await db.get_shop_config(ctx.guild.id)
        deal_ch = f"<#{cfg['deal_log_channel_id']}>" if cfg.get("deal_log_channel_id") else "Not set"
        fb_ch = f"<#{cfg['feedback_channel_id']}>" if cfg.get("feedback_channel_id") else "Not set"
        cat_ch = f"<#{cfg['purchase_category_id']}>" if cfg.get("purchase_category_id") else "Default"
        role_ch = f"<@&{cfg['staff_role_id']}>" if cfg.get("staff_role_id") else "Not set"
        embed = standard_embed(
            title=f"⚙️ Shop Setup Wizard • {cfg.get('shop_name', 'Kyoka Shop')}",
            description=(
                f"> Configure every storefront setting in seconds using the menus below.\n\n"
                f"🏪 **Shop Name:** `{cfg.get('shop_name', 'Kyoka Shop')}`\n"
                f"🪙 **LTC Address:** `{cfg.get('ltc_address') or 'Not set'}`\n"
                f"🧾 **Deal Log Channel:** {deal_ch}\n"
                f"⭐ **Feedback Channel:** {fb_ch}\n"
                f"📁 **Ticket Category:** {cat_ch}\n"
                f"🛡️ **Staff Role:** {role_ch}"
            ),
            color=0x5865F2,
        )
        await ctx.send(embed=embed, view=ShopSetupWizardView())

    @commands.command(name="shopstats", aliases=["storestats"], help="View shop revenue, order counts, low-stock alerts & catalog stats.")
    @commands.has_permissions(manage_messages=True)
    async def shop_stats_cmd(self, ctx: commands.Context):
        rev = await db.get_shop_revenue_stats(ctx.guild.id)
        items = await db.get_shop_items(ctx.guild.id)
        bundles = await db.get_shop_bundles(ctx.guild.id)
        stock_counts = await db.get_stock_counts(ctx.guild.id)
        low_stock = [f"`{i['name']}` ({stock_counts.get(i['name'], 0)} left)" for i in items if 0 < stock_counts.get(i["name"], 0) <= 3]
        top_p = "\n".join([f"• **{p[0]}:** `{p[1]}` sold" for p in rev["top_products"]]) if rev["top_products"] else "No sales yet"

        embed = standard_embed(
            title=f"📊 {ctx.guild.name} • Shop Analytics",
            description=(
                f"💰 **Total Revenue:** `${rev['total_revenue']:,.2f} USD` (`30d`: `${rev['monthly_revenue']:,.2f}` | `24h`: `${rev['daily_revenue']:,.2f}`)\n"
                f"📦 **Orders:** `{rev['completed_orders']}` completed / `{rev['total_orders']}` total\n"
                f"🛍️ **Catalog:** `{len(items)}` products • `{len(bundles)}` combo bundles\n"
                f"⚠️ **Low Stock Warnings (<=3):** {', '.join(low_stock) if low_stock else 'All stocked items healthy'}\n\n"
                f"🏆 **Best Sellers:**\n{top_p}"
            ),
            color=0x2ECC71,
        )
        await ctx.send(embed=embed)

    @commands.command(name="wishlist", aliases=["wl", "favorites"], help="Save favorite products for later or restock tracking. E.g. $wishlist add 1")
    async def wishlist_cmd(self, ctx: commands.Context, action: Optional[str] = None, item_id: Optional[int] = None):
        act = (action or "view").lower().strip()
        if act == "add":
            if not item_id:
                return await ctx.send(embed=error_embed("Missing ID", "Usage: `$wishlist add <Item ID>`"))
            item = await db.get_shop_item(item_id)
            if not item or int(item["guild_id"]) != ctx.guild.id:
                return await ctx.send(embed=error_embed("Not Found", f"No product found with ID `#{item_id}`."))
            await db.add_to_wishlist(ctx.guild.id, ctx.author.id, item_id)
            return await ctx.send(embed=success_embed("Added to Wishlist", f"❤️ Saved **{item['name']}** (`#{item_id}`) to your wishlist!"))
        if act in ("remove", "del", "rm"):
            if not item_id:
                return await ctx.send(embed=error_embed("Missing ID", "Usage: `$wishlist remove <Item ID>`"))
            removed = await db.remove_from_wishlist(ctx.guild.id, ctx.author.id, item_id)
            return await ctx.send(embed=success_embed("Removed", f"Removed item `#{item_id}` from your wishlist.") if removed else info_embed("Not Found", f"Item `#{item_id}` was not in your wishlist."))
        if act == "clear":
            await db.clear_wishlist(ctx.guild.id, ctx.author.id)
            return await ctx.send(embed=info_embed("Wishlist Cleared", "All items removed from your wishlist."))

        w_items = await db.get_wishlist(ctx.guild.id, ctx.author.id)
        if not w_items:
            return await ctx.send(embed=info_embed("Your Wishlist", "Your wishlist is empty.\nSave products with `$wishlist add <Item ID>`!"))
        lines = [f"• `#{w['item_id']}` **{w['name']}** — `{w['price']}` (`{w['category']}`)" for w in w_items]
        await ctx.send(embed=standard_embed(title=f"❤️ {ctx.author.display_name}'s Wishlist", description="\n".join(lines), color=0xE91E63))

    @commands.group(name="bundle", aliases=["bundles"], invoke_without_command=True, help="View or manage special discounted shop combo bundles. E.g. $bundles")
    async def bundle_group(self, ctx: commands.Context):
        bundles = await db.get_shop_bundles(ctx.guild.id)
        if not bundles:
            return await ctx.send(embed=info_embed(
                "Combo Bundles",
                "No combo bundles are listed yet.\n*Admins can create one with `$bundle add Name | $Price | Included Items | Savings Note`.*",
            ))
        embed = standard_embed(title=f"🎁 {ctx.guild.name} • Combo Bundles", color=0x2ECC71)
        for b in bundles:
            note = f"\n🔥 *{b['discount_note']}*" if b.get("discount_note") else ""
            embed.add_field(
                name=f"🎁 #{b['id']} • {b['name']} — `{b['price']}`",
                value=f"📦 **Includes:** {b['items_summary']}{note}",
                inline=False,
            )
        await ctx.send(embed=embed)

    @bundle_group.command(name="add", help="Create a new shop bundle. E.g. $bundle add Starter Pack | $12 | Nitro + Boosts | Save 25%!")
    @commands.has_permissions(administrator=True)
    async def bundle_add(self, ctx: commands.Context, *, details: str):
        parts = [p.strip() for p in details.split("|")]
        if len(parts) < 3:
            return await ctx.send(embed=error_embed("Invalid Format", "Format: `$bundle add <Name> | <Price> | <Items Included> | [Note]`"))
        name, price, summary = parts[0], parts[1], parts[2]
        note = parts[3] if len(parts) > 3 else ""
        bid = await db.add_shop_bundle(ctx.guild.id, name, price, summary, note)
        await send_bot_log(
            self.bot, ctx.guild, "shop", f"Bundle Added • #{bid} {name}",
            f"**Price:** `{price}` • **Includes:** {summary}", actor=ctx.author,
        )
        await ctx.send(embed=success_embed("Bundle Created", f"🎁 **#{bid} {name}** (`{price}`) added!\n**Includes:** {summary}"))

    @bundle_group.command(name="remove", aliases=["del", "delete"], help="Remove a shop bundle by ID. E.g. $bundle remove 1")
    @commands.has_permissions(administrator=True)
    async def bundle_remove(self, ctx: commands.Context, bundle_id: int):
        ok = await db.remove_shop_bundle(ctx.guild.id, bundle_id)
        if ok:
            await send_bot_log(self.bot, ctx.guild, "shop", f"Bundle Removed • #{bundle_id}", "Removed combo bundle.", actor=ctx.author)
            await ctx.send(embed=success_embed("Bundle Removed", f"Deleted bundle `#{bundle_id}`."))
        else:
            await ctx.send(embed=error_embed("Not Found", f"No bundle found with ID `#{bundle_id}`."))

    @commands.command(name="shopremove", aliases=["shopdel"], help="Remove an item from the shop by ID. E.g. $shopremove 3")
    @commands.has_permissions(administrator=True)
    async def shop_remove(self, ctx: commands.Context, item_id: int):
        removed = await db.remove_shop_item(ctx.guild.id, item_id)
        if removed:
            await send_bot_log(self.bot, ctx.guild, "shop", f"Product Removed • #{item_id}", "Removed item from catalog.", actor=ctx.author)
            await ctx.send(embed=success_embed("Item Removed", f"Successfully removed item `#{item_id}` from the shop."))
        else:
            await ctx.send(embed=error_embed("Item Not Found", f"No item found with ID `#{item_id}`."))

    @commands.command(name="shoplist", help="Admin overview of all shop items and IDs.")
    @commands.has_permissions(administrator=True)
    async def shop_list(self, ctx: commands.Context):
        items = await db.get_shop_items(ctx.guild.id)
        if not items:
            return await ctx.send(embed=info_embed("Shop Inventory", "No items in shop. Use `$shopadd` to add items."))

        lines = []
        for i in items:
            lines.append(f"**#{i['id']}** | **{i['name']}** - `{i['price']}` (`{i['category']}`)")

        embed = standard_embed(
            title="📋 Shop Inventory Admin List",
            description="\n".join(lines)
        )
        await ctx.send(embed=embed)

    @commands.command(name="payment", aliases=["wallets", "payments", "gateways"], help="View accepted shop payment methods and wallet addresses.")
    async def view_payment(self, ctx: commands.Context):
        methods = await db.get_payment_methods(ctx.guild.id)
        if not methods:
            embed = info_embed(
                "Payment Gateways",
                "No payment methods currently listed in this server.\n\n"
                "💡 **Admin Quick Setup:**\n"
                "• Add a method: `$setpayment <Method Name> | <Wallet/Address> | [Note]`\n"
                "• *Example:* `$setpayment Litecoin (LTC) | ltc1q9... | 1 confirmation required`"
            )
            if ctx.author.guild_permissions.administrator:
                view = PaymentAdminControlsView([], ctx.guild.id)
                return await ctx.send(embed=embed, view=view)
            return await ctx.send(embed=embed)

        embed = standard_embed(
            title=f"💳 {ctx.guild.name} • Official Payment Gateways",
            description=(
                "> Send funds only to the verified addresses below. Confirm transaction ID in ticket.\n\n"
                "💡 **Admin Controls:**\n"
                "• **Add:** `$setpayment <Name> | <Address> | [Note]`\n"
                "• **Delete:** `$delpayment <ID or Name>` (e.g. `$delpayment 1` or `$delpayment LTC`)\n"
            ),
            color=0x2ECC71
        )
        for m in methods:
            note_str = f"\n└ ℹ️ *{m['note']}*" if m.get('note') else ""
            embed.add_field(
                name=f"🔹 #{m['id']} • {m['method_name']}",
                value=f"```{m['address']}```{note_str}",
                inline=False
            )
        embed.set_footer(text="Kyoka Financial Security • Verified Addresses")

        if ctx.author.guild_permissions.administrator:
            view = PaymentAdminControlsView(methods, ctx.guild.id)
            await ctx.send(embed=embed, view=view)
        else:
            await ctx.send(embed=embed)

    @commands.command(name="setpayment", aliases=["addpay"], help="Add or update a payment method. E.g. $setpayment LTC | ltc1q... | Fast confirmations")
    @commands.has_permissions(administrator=True)
    async def set_payment(self, ctx: commands.Context, *, details: str = None):
        if not details or "|" not in details:
            return await ctx.send(embed=error_embed(
                "Invalid Format",
                "**Usage:** `$setpayment <Method Name> | <Wallet/Details> | [Note]`\n\n"
                "**Examples:**\n"
                "• `$setpayment Litecoin (LTC) | ltc1q9... | 1 confirmation required`\n"
                "• `$setpayment PayPal | billing@kyoka.store | Friends & Family only`\n"
                "• `$setpayment CashApp | $KyokaStore | Instant verification`\n\n"
                "*Tip: You can also click the `➕ Add Payment Method` button on `$payment`!*"
            ))

        parts = [p.strip() for p in details.split("|")]
        if len(parts) < 2 or not parts[0] or not parts[1]:
            return await ctx.send(embed=error_embed(
                "Invalid Format",
                "Format: `$setpayment <Method Name> | <Wallet/Details> | [Note]`\nExample: `$setpayment Litecoin (LTC) | ltc1q9... | 1 confirmation required`"
            ))

        method_name = parts[0]
        address = parts[1]
        note = parts[2] if len(parts) > 2 else ""

        mid = await db.add_payment_method(ctx.guild.id, method_name, address, note)
        embed = success_embed(
            "Payment Method Added",
            f"✅ **#{mid} • {method_name}** has been added to the storefront!\n\n"
            f"• **ID:** `#{mid}`\n"
            f"• **Address:** `{address}`\n"
            f"• **Note:** {note or 'None'}\n\n"
            f"💡 *To remove this method later, run:* `$delpayment {mid}` or `$delpayment {method_name.split()[0]}`"
        )
        await ctx.send(embed=embed)

    @commands.command(name="delpayment", aliases=["removepayment", "delpay", "deletepayment"], help="Delete a payment method by ID or Name. E.g. $delpayment 2 or $delpayment LTC")
    @commands.has_permissions(administrator=True)
    async def del_payment(self, ctx: commands.Context, *, query: str = None):
        methods = await db.get_payment_methods(ctx.guild.id)
        if not methods:
            return await ctx.send(embed=info_embed(
                "Payment Gateways",
                "No payment methods are currently configured in this server.\n"
                "Use `$setpayment <Name> | <Address> | [Note]` to add one!"
            ))

        # If user didn't specify query, present an interactive dropdown + list of methods!
        if not query or not query.strip():
            desc = (
                "> **Select a payment method from the dropdown below to delete it immediately,**\n"
                "> or type `$delpayment <ID or Name>` directly.\n\n"
                "**Active Payment Methods in Shop:**\n"
            )
            for m in methods:
                desc += f"• **#{m['id']}** — `{m['method_name']}` (`{m['address'][:30]}...`)\n"

            embed = standard_embed(
                title="🗑️ Remove Payment Gateway",
                description=desc,
                color=0xED4245
            )
            embed.set_footer(text="Select from dropdown below to delete immediately")
            view = PaymentDeleteView(methods, ctx.guild.id)
            return await ctx.send(embed=embed, view=view)

        query = query.strip()
        target_id = None
        target_name = None

        if query.isdigit():
            target_id = int(query)
            match = next((m for m in methods if m['id'] == target_id), None)
            if match:
                target_name = match['method_name']
        else:
            # Case-insensitive search by method name or address
            matches = [m for m in methods if query.lower() in m['method_name'].lower() or query.lower() in m['address'].lower()]
            if len(matches) == 1:
                target_id = matches[0]['id']
                target_name = matches[0]['method_name']
            elif len(matches) > 1:
                options_str = "\n".join([f"• **#{m['id']}** • `{m['method_name']}`" for m in matches])
                return await ctx.send(embed=warning_embed(
                    "Multiple Payment Methods Match",
                    f"Multiple methods match `{query}`. Please specify the exact ID:\n\n{options_str}\n\n*Example:* `$delpayment {matches[0]['id']}`"
                ))

        if target_id is not None:
            removed = await db.remove_payment_method(ctx.guild.id, target_id)
            if removed:
                name_display = f"**#{target_id} • {target_name}**" if target_name else f"`#{target_id}`"
                return await ctx.send(embed=success_embed(
                    "Payment Method Removed",
                    f"Successfully deleted {name_display} from the storefront.\nRun `$payment` to inspect your updated gateways."
                ))

        # Not found
        avail_str = "\n".join([f"• **#{m['id']}** • `{m['method_name']}`" for m in methods])
        await ctx.send(embed=error_embed(
            "Payment Method Not Found",
            f"No payment method matched `{query}`.\n\n"
            f"**Currently Active Methods:**\n{avail_str}\n\n"
            f"💡 *Tip:* Run `$delpayment {methods[0]['id']}` or just `$delpayment` to select from an interactive dropdown!"
        ))

    @commands.command(name="tos", aliases=["terms"], help="View shop Terms of Service, warranty, and refund policy.")
    async def view_tos(self, ctx: commands.Context):
        tos_text = await db.get_shop_tos(ctx.guild.id)
        if not tos_text:
            tos_text = (
                "**1. General Terms:**\nAll sales are final once delivered unless specified otherwise.\n\n"
                "**2. Warranty & Replacements:**\nReplacements are offered if reported within 24 hours with valid proof.\n\n"
                "**3. Payments:**\nOnly send payments to official addresses listed in `$payment`.\n\n"
                "**4. Chargebacks:**\nAny unauthorized chargebacks will lead to a permanent ban & scammer report."
            )

        embed = standard_embed(
            title=f"📜 {ctx.guild.name} • Terms of Service & Policy",
            description=tos_text,
            color=0xFEE75C
        )
        embed.set_footer(text="By purchasing from our shop, you automatically agree to these terms.")
        await ctx.send(embed=embed)

    @commands.command(name="settos", help="Set the shop Terms of Service text.")
    @commands.has_permissions(administrator=True)
    async def set_tos(self, ctx: commands.Context, *, text: str):
        await db.set_shop_tos(ctx.guild.id, text)
        await ctx.send(embed=success_embed("TOS Updated", "Shop Terms of Service have been successfully updated!"))

    @commands.command(name="restock", help="Broadcast an official shop restock alert with an instant 1-click buy button. E.g. $restock #announcements @everyone Nitro 1 Year | $15.00 | 50 in stock!")
    @commands.has_permissions(administrator=True)
    async def restock_announcement(self, ctx: commands.Context, *, raw_input: str = None):
        """
        Broadcasts a restock alert with optional @everyone/@here ping and instant order button.
        Examples:
        • $restock #announcements @everyone Nitro 1 Year | $15.00 | 50 units in stock!
        • $restock @everyone Nitro 1 Month | $5.00
        • $restock #updates Spotify 1 Year restocked!
        """
        if not raw_input or not raw_input.strip():
            return await ctx.send(embed=error_embed(
                "Missing Restock Details",
                "**Usage:** `$restock [#channel] [@everyone|@here] <Item Name> | <Price> | [Details]`\n\n"
                "**Examples:**\n"
                "• `$restock #announcements @everyone Nitro 1 Year | $15.00 | 50 in stock! Instant delivery.`\n"
                "• `$restock @everyone Spotify Premium 1 Year | $12.00 | Fresh accounts restocked!`"
            ))

        target_channel = ctx.channel
        text = raw_input.strip()

        # Check if first token is a channel mention (e.g. <#123456789>)
        tokens = text.split(maxsplit=1)
        if tokens[0].startswith("<#") and tokens[0].endswith(">"):
            try:
                chan_id = int(tokens[0].replace("<#", "").replace(">", ""))
                found_chan = ctx.guild.get_channel(chan_id)
                if found_chan and isinstance(found_chan, discord.TextChannel):
                    target_channel = found_chan
                    text = tokens[1] if len(tokens) > 1 else ""
            except Exception:
                pass

        # Check for @everyone or @here mentions
        mention_str = ""
        if "@everyone" in text:
            mention_str = "@everyone"
            text = text.replace("@everyone", "").strip()
        elif "@here" in text:
            mention_str = "@here"
            text = text.replace("@here", "").strip()

        # Parse pipe syntax if provided
        parts = [p.strip() for p in text.split("|")]
        item_name = parts[0]
        price_str = parts[1] if len(parts) > 1 else None
        extra_details = parts[2] if len(parts) > 2 else None

        # If price wasn't specified via pipe, check database
        if not price_str:
            items = await db.get_shop_items(ctx.guild.id)
            for it in items:
                if it["name"].lower() in item_name.lower():
                    price_str = it["price"]
                    if not extra_details and it.get("description"):
                        extra_details = it["description"]
                    break

        # Check real-time stock count from DB
        stock_count = await db.get_item_stock_count(ctx.guild.id, item_name)
        stock_display = f"🟢 **{stock_count} units available**" if stock_count > 0 else "🟢 **Fresh Batch In Stock**"

        # Fetch accepted payment methods
        payment_methods = await db.get_payment_methods(ctx.guild.id)
        pm_names = ", ".join([f"`{pm['method_name']}`" for pm in payment_methods[:4]]) if payment_methods else "`Crypto (LTC/BTC)`, `PayPal`, `CashApp`"

        embed = standard_embed(
            title=f"🔥 MASSIVE SHOP RESTOCK ALERT • {item_name}",
            description=(
                f"Fresh inventory has just been restocked in the store!\n"
                f"Grab yours now before stock sells out!\n\n"
                f"📦 **Product:** `{item_name}`\n"
                f"💰 **Price:** `{price_str or 'See Catalog ($shop)'}`\n"
                f"📊 **Availability:** {stock_display}\n"
                f"💳 **Accepted Gateways:** {pm_names}\n"
                f"⚡ **Delivery:** Instant automated delivery with warranty!\n"
            ),
            color=0x2ECC71
        )
        if extra_details:
            embed.add_field(name="📝 Details & Features", value=f"```{extra_details}```", inline=False)

        if ctx.guild.icon:
            embed.set_thumbnail(url=ctx.guild.icon.url)
        embed.set_footer(text=f"Kyoka Official Store • Click the button below to buy instantly!")

        view = RestockBuyView(item_name)
        allowed = discord.AllowedMentions(everyone=True, roles=True, users=True)

        if mention_str:
            await target_channel.send(content=mention_str, embed=embed, view=view, allowed_mentions=allowed)
        else:
            await target_channel.send(embed=embed, view=view)

        # Notify wishlist watchers cleanly if any exist
        try:
            watchers = await db.get_item_wishlist_users(ctx.guild.id, item_name)
            if watchers:
                mentions = " ".join(f"<@{uid}>" for uid in watchers[:15])
                await target_channel.send(f"❤️ **Wishlist Alert:** {mentions} — `{item_name}` was just restocked!")
        except Exception:
            pass

        await send_bot_log(
            self.bot, ctx.guild, "shop", f"Restock Broadcast • {item_name}",
            f"Posted restock announcement in {target_channel.mention} (`{price_str or 'N/A'}`).",
            actor=ctx.author,
        )

        if target_channel.id != ctx.channel.id:
            await ctx.send(embed=success_embed("Restock Alert Sent", f"Broadcasted restock alert to {target_channel.mention}!"))

async def setup(bot: commands.Bot):
    await bot.add_cog(Shop(bot))
