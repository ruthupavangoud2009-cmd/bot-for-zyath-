import discord
from discord import app_commands
from discord.ext import commands
from typing import Optional
from utils.database import db
from utils.embeds import standard_embed, success_embed, error_embed, info_embed
from utils.bot_logger import LOG_CATEGORIES, send_bot_log


async def build_botlogs_embed(guild: discord.Guild, cfg: dict) -> discord.Embed:
    ch_id = cfg.get("log_channel_id")
    ch_mention = f"<#{ch_id}> (`{ch_id}`)" if ch_id else "❌ **Not Set** — Run `$setbotlogs #channel` or pick one below!"
    master_badge = "🟢 **ACTIVE**" if cfg.get("enabled", True) else "🔴 **PAUSED**"

    status_lines = []
    for cat_key, (col, label, _color, desc) in LOG_CATEGORIES.items():
        on = cfg.get(col, True)
        icon = "🟢" if on else "⚫"
        status_lines.append(f"{icon} **{label}** (`{cat_key}`)\n└ *{desc}*")

    embed = standard_embed(
        title=f"📋 Bot Logging Control Center • {guild.name}",
        description=(
            f"> Set one channel and let Kyoka automatically log **everything** happening across your server and bot.\n\n"
            f"📺 **Log Channel:** {ch_mention}\n"
            f"⚡ **Master Switch:** {master_badge}\n\n"
            f"__**Tracked Log Categories:**__\n" + "\n".join(status_lines)
        ),
        color=0x57F287 if ch_id and cfg.get("enabled", True) else 0x5865F2,
        thumbnail=guild.icon.url if guild.icon else None,
    )
    embed.set_footer(text="Quick setup: $setbotlogs #channel • Toggle any category with $botlogs toggle <category>")
    return embed


class LogChannelSelect(discord.ui.ChannelSelect):
    def __init__(self):
        super().__init__(
            placeholder="📺 Pick a Bot Log Channel...",
            channel_types=[discord.ChannelType.text],
            min_values=1,
            max_values=1,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message(
                embed=error_embed("Permission Denied", "Administrator permission is required."),
                ephemeral=True,
            )
        selected = self.values[0]
        cfg = await db.set_bot_log_channel(interaction.guild_id, selected.id)
        embed = await build_botlogs_embed(interaction.guild, cfg)
        await interaction.response.edit_message(embed=embed, view=self.view)
        await send_bot_log(
            interaction.client,
            interaction.guild,
            "server",
            "Bot Log Channel Configured",
            f"All enabled bot activity will now be logged in {selected.mention}.",
            actor=interaction.user,
            force=True,
        )


class LogCategoryToggleSelect(discord.ui.Select):
    def __init__(self, cfg: dict):
        options = []
        for key, (col, label, _color, desc) in LOG_CATEGORIES.items():
            enabled = cfg.get(col, True)
            options.append(
                discord.SelectOption(
                    label=f"{'ON' if enabled else 'OFF'} • {label}",
                    value=key,
                    description=f"Toggle {key}: {desc[:75]}",
                    emoji="🟢" if enabled else "⚫",
                )
            )
        super().__init__(
            placeholder="🎛️ Toggle a Specific Log Category...",
            min_values=1,
            max_values=1,
            options=options,
            row=1,
        )

    async def callback(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message(
                embed=error_embed("Permission Denied", "Administrator permission is required."),
                ephemeral=True,
            )
        cat_key = self.values[0]
        col = LOG_CATEGORIES[cat_key][0]
        cfg = await db.get_bot_log_settings(interaction.guild_id)
        new_cfg = await db.set_bot_log_toggle(interaction.guild_id, col, not cfg.get(col, True))
        new_view = BotLogsDashboardView(new_cfg)
        embed = await build_botlogs_embed(interaction.guild, new_cfg)
        await interaction.response.edit_message(embed=embed, view=new_view)


class BotLogsDashboardView(discord.ui.View):
    def __init__(self, cfg: dict):
        super().__init__(timeout=300)
        self.add_item(LogChannelSelect())
        self.add_item(LogCategoryToggleSelect(cfg))

    async def _guard(self, interaction: discord.Interaction) -> bool:
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                embed=error_embed("Permission Denied", "Administrator permission is required."),
                ephemeral=True,
            )
            return False
        return True

    @discord.ui.button(label="Toggle On/Off", style=discord.ButtonStyle.primary, emoji="⚡", row=2)
    async def toggle_master(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        cfg = await db.get_bot_log_settings(interaction.guild_id)
        new_cfg = await db.set_bot_log_toggle(interaction.guild_id, "enabled", not cfg.get("enabled", True))
        embed = await build_botlogs_embed(interaction.guild, new_cfg)
        await interaction.response.edit_message(embed=embed, view=BotLogsDashboardView(new_cfg))

    @discord.ui.button(label="Enable All", style=discord.ButtonStyle.success, emoji="✅", row=2)
    async def enable_all(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        new_cfg = await db.set_all_bot_log_toggles(interaction.guild_id, True)
        embed = await build_botlogs_embed(interaction.guild, new_cfg)
        await interaction.response.edit_message(embed=embed, view=BotLogsDashboardView(new_cfg))

    @discord.ui.button(label="Pause All Categories", style=discord.ButtonStyle.secondary, emoji="⏸️", row=2)
    async def disable_all(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        new_cfg = await db.set_all_bot_log_toggles(interaction.guild_id, False)
        embed = await build_botlogs_embed(interaction.guild, new_cfg)
        await interaction.response.edit_message(embed=embed, view=BotLogsDashboardView(new_cfg))

    @discord.ui.button(label="Send Test Log", style=discord.ButtonStyle.secondary, emoji="🧪", row=2)
    async def send_test(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        cfg = await db.get_bot_log_settings(interaction.guild_id)
        if not cfg.get("log_channel_id"):
            return await interaction.response.send_message(
                embed=error_embed("No Log Channel", "Pick a log channel first or run `$setbotlogs #channel`."),
                ephemeral=True,
            )
        sent = await send_bot_log(
            interaction.client,
            interaction.guild,
            "server",
            "Diagnostic Test Log",
            "This test confirms your unified Bot Log channel is connected and receiving embeds cleanly.",
            actor=interaction.user,
            fields=[
                ("Channel", f"<#{cfg['log_channel_id']}>", True),
                ("Status", "Operational", True),
            ],
            force=True,
        )
        if sent:
            await interaction.response.send_message(
                embed=success_embed("Test Log Sent", f"Posted a sample audit log inside <#{cfg['log_channel_id']}>."),
                ephemeral=True,
            )
        else:
            await interaction.response.send_message(
                embed=error_embed("Delivery Failed", "Could not send a message to the configured channel. Check bot permissions!"),
                ephemeral=True,
            )


class BotLogs(commands.Cog):
    """Unified configurable bot activity & server event logging suite."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(
        name="setbotlogs",
        aliases=["setbotlog", "setlogs", "botlogsetup", "logsetup"],
        help="Set the master channel where all bot activity logs are sent. E.g. $setbotlogs #bot-logs",
    )
    @commands.has_permissions(administrator=True)
    async def set_bot_logs_cmd(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        cfg = await db.set_bot_log_channel(ctx.guild.id, channel.id)
        sent = await send_bot_log(
            self.bot,
            ctx.guild,
            "server",
            "Bot Log Channel Enabled",
            f"All bot events, commands, shop orders, moderation actions, games & errors will now stream to {channel.mention}.",
            actor=ctx.author,
            fields=[("Configured By", ctx.author.mention, True), ("Channel", channel.mention, True)],
            force=True,
        )
        note = " A confirmation log was posted inside the channel." if sent else " (⚠️ Check my Send Messages / Embed Links permissions in that channel.)"
        embed = await build_botlogs_embed(ctx.guild, cfg)
        await ctx.send(
            content=f"✅ Bot logging channel set to {channel.mention}!{note}",
            embed=embed,
            view=BotLogsDashboardView(cfg),
        )

    @commands.group(
        name="botlogs",
        aliases=["botlog", "logs", "logsettings"],
        invoke_without_command=True,
        help="Open the interactive Bot Logging dashboard to view or toggle log categories.",
    )
    @commands.has_permissions(administrator=True)
    async def botlogs_group(self, ctx: commands.Context):
        cfg = await db.get_bot_log_settings(ctx.guild.id)
        embed = await build_botlogs_embed(ctx.guild, cfg)
        await ctx.send(embed=embed, view=BotLogsDashboardView(cfg))

    @botlogs_group.command(name="channel", aliases=["set"], help="Set the bot log channel. E.g. $botlogs channel #bot-logs")
    @commands.has_permissions(administrator=True)
    async def botlogs_channel(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        await self.set_bot_logs_cmd(ctx, channel)

    @botlogs_group.command(name="enable", aliases=["on"], help="Enable bot logging (or enable all categories with `$botlogs enable all`).")
    @commands.has_permissions(administrator=True)
    async def botlogs_enable(self, ctx: commands.Context, scope: str = "master"):
        if scope.lower() == "all":
            await db.set_all_bot_log_toggles(ctx.guild.id, True)
            return await ctx.send(embed=success_embed("Bot Logs Enabled", "Master logging and **all** categories are now enabled."))
        await db.set_bot_log_toggle(ctx.guild.id, "enabled", True)
        await ctx.send(embed=success_embed("Bot Logs Active", "Master bot logging has been turned **ON**."))

    @botlogs_group.command(name="disable", aliases=["off", "pause"], help="Pause bot logging cleanly without losing your channel setup.")
    @commands.has_permissions(administrator=True)
    async def botlogs_disable(self, ctx: commands.Context):
        await db.set_bot_log_toggle(ctx.guild.id, "enabled", False)
        await ctx.send(embed=info_embed("Bot Logs Paused", "Master bot logging has been paused. Run `$botlogs enable` to resume."))

    @botlogs_group.command(
        name="toggle",
        help="Toggle a specific log category on/off (commands, shop, moderation, messages, members, tickets, games, errors, server, all).",
    )
    @commands.has_permissions(administrator=True)
    async def botlogs_toggle(self, ctx: commands.Context, category: str):
        key = category.lower().strip()
        if key == "all":
            cfg = await db.get_bot_log_settings(ctx.guild.id)
            target = not cfg.get("enabled", True)
            await db.set_all_bot_log_toggles(ctx.guild.id, target)
            return await ctx.send(
                embed=success_embed("All Categories Updated", f"Set all log categories to **{'ON' if target else 'OFF'}**.")
            )
        if key not in LOG_CATEGORIES:
            valid_keys = ", ".join(f"`{k}`" for k in LOG_CATEGORIES)
            return await ctx.send(embed=error_embed("Unknown Category", f"Valid categories: {valid_keys}, or `all`."))
        col, label, _color, _desc = LOG_CATEGORIES[key]
        cfg = await db.get_bot_log_settings(ctx.guild.id)
        new_val = not cfg.get(col, True)
        await db.set_bot_log_toggle(ctx.guild.id, col, new_val)
        await ctx.send(
            embed=success_embed("Log Category Updated", f"{label} logging is now **{'🟢 ON' if new_val else '⚫ OFF'}**.")
        )

    @botlogs_group.command(name="test", help="Send a diagnostic test embed to your configured bot log channel.")
    @commands.has_permissions(administrator=True)
    async def botlogs_test(self, ctx: commands.Context):
        cfg = await db.get_bot_log_settings(ctx.guild.id)
        if not cfg.get("log_channel_id"):
            return await ctx.send(embed=error_embed("No Log Channel", "Run `$setbotlogs #channel` first!"))
        ok = await send_bot_log(
            self.bot,
            ctx.guild,
            "server",
            "Diagnostic Test Log",
            "Live test triggered via `$botlogs test`.",
            actor=ctx.author,
            fields=[("Triggered By", ctx.author.mention, True), ("Channel", f"<#{cfg['log_channel_id']}>", True)],
            force=True,
        )
        if ok:
            await ctx.send(embed=success_embed("Test Log Delivered", f"Check <#{cfg['log_channel_id']}>!"))
        else:
            await ctx.send(embed=error_embed("Delivery Failed", "Bot could not post to the configured log channel."))

    @botlogs_group.command(name="reset", help="Clear the bot log channel and reset all logging toggles to defaults.")
    @commands.has_permissions(administrator=True)
    async def botlogs_reset(self, ctx: commands.Context):
        await db.reset_bot_log_settings(ctx.guild.id)
        await ctx.send(embed=info_embed("Bot Logs Reset", "Cleared log channel configuration and restored default category settings."))

    @app_commands.command(name="botlogs", description="Configure or view the server's unified Bot Logs channel and toggles.")
    @app_commands.describe(channel="Optional channel to immediately set as your Bot Log channel.")
    @app_commands.checks.has_permissions(administrator=True)
    async def slash_botlogs(self, interaction: discord.Interaction, channel: Optional[discord.TextChannel] = None):
        if channel:
            cfg = await db.set_bot_log_channel(interaction.guild_id, channel.id)
            await send_bot_log(
                self.bot,
                interaction.guild,
                "server",
                "Bot Log Channel Configured (/botlogs)",
                f"Bot logs routed to {channel.mention}.",
                actor=interaction.user,
                force=True,
            )
        else:
            cfg = await db.get_bot_log_settings(interaction.guild_id)
        embed = await build_botlogs_embed(interaction.guild, cfg)
        await interaction.response.send_message(embed=embed, view=BotLogsDashboardView(cfg), ephemeral=True)

    # ==========================================
    # AUTOMATIC EVENT AUDIT LISTENERS
    # ==========================================
    @commands.Cog.listener()
    async def on_command_completion(self, ctx: commands.Context):
        if not ctx.guild or ctx.author.bot:
            return
        cmd_name = ctx.command.qualified_name if ctx.command else "unknown"
        # Skip noisy recursive self-logs when toggling logs if desired? Keeping commands visible is helpful; just keep clean.
        raw_content = ctx.message.content if ctx.message else cmd_name
        await send_bot_log(
            self.bot,
            ctx.guild,
            "commands",
            f"Prefix Command: ${cmd_name}",
            f"**User:** {ctx.author.mention} (`{ctx.author.id}`)\n**Channel:** {ctx.channel.mention}\n**Input:** `{raw_content[:250]}`",
            actor=ctx.author,
            fields=[("Jump", f"[Go to message]({ctx.message.jump_url})" if ctx.message else "—", True)],
        )

    @commands.Cog.listener()
    async def on_app_command_completion(self, interaction: discord.Interaction, command: app_commands.Command):
        if not interaction.guild or interaction.user.bot:
            return
        ch_str = interaction.channel.mention if interaction.channel else "Unknown"
        await send_bot_log(
            self.bot,
            interaction.guild,
            "commands",
            f"Slash Command: /{command.qualified_name}",
            f"**User:** {interaction.user.mention} (`{interaction.user.id}`)\n**Channel:** {ch_str}",
            actor=interaction.user,
        )

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if not message.guild or not message.author or message.author.bot:
            return
        cfg = await db.get_bot_log_settings(message.guild.id)
        if cfg.get("log_channel_id") and message.channel.id == int(cfg["log_channel_id"]):
            return
        content = message.content or "*[No text content]*"
        attachments = f"\n📎 **Attachments:** {len(message.attachments)} file(s)" if message.attachments else ""
        await send_bot_log(
            self.bot,
            message.guild,
            "messages",
            "Message Deleted",
            f"**Author:** {message.author.mention} (`{message.author.id}`)\n**Channel:** {message.channel.mention}{attachments}",
            actor=message.author,
            fields=[("Content", content[:950], False)],
        )

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if not after.guild or not after.author or after.author.bot:
            return
        if before.content == after.content:
            return
        cfg = await db.get_bot_log_settings(after.guild.id)
        if cfg.get("log_channel_id") and after.channel.id == int(cfg["log_channel_id"]):
            return
        await send_bot_log(
            self.bot,
            after.guild,
            "messages",
            "Message Edited",
            f"**Author:** {after.author.mention}\n**Channel:** {after.channel.mention} • [Jump]({after.jump_url})",
            actor=after.author,
            fields=[
                ("Before", before.content[:950] or "—", False),
                ("After", after.content[:950] or "—", False),
            ],
        )

    @commands.Cog.listener()
    async def on_bulk_message_delete(self, messages: list[discord.Message]):
        if not messages:
            return
        first = messages[0]
        if not first.guild:
            return
        await send_bot_log(
            self.bot,
            first.guild,
            "messages",
            "Bulk Message Purge",
            f"**{len(messages)}** messages deleted in {first.channel.mention}.",
            color=0xED4245,
        )

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        created_ts = int(member.created_at.timestamp())
        await send_bot_log(
            self.bot,
            member.guild,
            "members",
            "Member Joined",
            f"{member.mention} joined **{member.guild.name}**.",
            color=0x57F287,
            actor=member,
            fields=[
                ("Account Created", f"<t:{created_ts}:R>", True),
                ("Member Count", f"{member.guild.member_count:,}", True),
            ],
        )

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        roles = [r.mention for r in member.roles if r.name != "@everyone"]
        roles_str = ", ".join(roles[:10]) if roles else "None"
        await send_bot_log(
            self.bot,
            member.guild,
            "members",
            "Member Left",
            f"{member.mention} (`{member}`) left the server.",
            color=0xFEE75C,
            actor=member,
            fields=[
                ("Roles", roles_str, False),
                ("Member Count", f"{member.guild.member_count:,}", True),
            ],
        )

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        if before.nick != after.nick:
            await send_bot_log(
                self.bot,
                after.guild,
                "members",
                "Nickname Updated",
                f"{after.mention} nickname changed.",
                actor=after,
                fields=[
                    ("Before", before.nick or before.name, True),
                    ("After", after.nick or after.name, True),
                ],
            )
        added = [r for r in after.roles if r not in before.roles]
        removed = [r for r in before.roles if r not in after.roles]
        if added or removed:
            fields = []
            if added:
                fields.append(("Added Roles", ", ".join(r.mention for r in added[:10]), True))
            if removed:
                fields.append(("Removed Roles", ", ".join(r.mention for r in removed[:10]), True))
            await send_bot_log(
                self.bot,
                after.guild,
                "members",
                "Member Roles Updated",
                f"Role changes for {after.mention}.",
                actor=after,
                fields=fields,
            )

    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        await send_bot_log(
            self.bot,
            guild,
            "moderation",
            "Member Banned",
            f"{user.mention} (`{user}` • `{user.id}`) was banned from **{guild.name}**.",
            color=0xED4245,
            actor=user,
        )

    @commands.Cog.listener()
    async def on_member_unban(self, guild: discord.Guild, user: discord.User):
        await send_bot_log(
            self.bot,
            guild,
            "moderation",
            "Member Unbanned",
            f"{user.mention} (`{user}` • `{user.id}`) was unbanned in **{guild.name}**.",
            color=0x57F287,
            actor=user,
        )

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if member.bot or before.channel == after.channel:
            return
        if not before.channel and after.channel:
            desc = f"{member.mention} joined voice channel {after.channel.mention}."
        elif before.channel and not after.channel:
            desc = f"{member.mention} left voice channel {before.channel.mention}."
        else:
            desc = f"{member.mention} moved from {before.channel.mention} to {after.channel.mention}."
        await send_bot_log(self.bot, member.guild, "members", "Voice Activity", desc, actor=member)

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel):
        await send_bot_log(
            self.bot,
            channel.guild,
            "server",
            "Channel Created",
            f"Channel {channel.mention} (`{channel.name}` • `{channel.type}`) created.",
            color=0x57F287,
        )

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        await send_bot_log(
            self.bot,
            channel.guild,
            "server",
            "Channel Deleted",
            f"Channel **#{channel.name}** (`{channel.id}`) deleted.",
            color=0xED4245,
        )

    @commands.Cog.listener()
    async def on_guild_role_create(self, role: discord.Role):
        await send_bot_log(
            self.bot,
            role.guild,
            "server",
            "Role Created",
            f"Role {role.mention} (`{role.id}`) was created.",
            color=0x57F287,
        )

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role: discord.Role):
        await send_bot_log(
            self.bot,
            role.guild,
            "server",
            "Role Deleted",
            f"Role **@{role.name}** (`{role.id}`) was deleted.",
            color=0xED4245,
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(BotLogs(bot))
