import ast
import asyncio
import glob
import os
import re
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import AsyncMock, MagicMock

# Allow tests to exercise real SQLite SQL in utils/database.py even in minimal CI/Termux venvs without aiosqlite installed.
if "aiosqlite" not in sys.modules:
    try:
        import aiosqlite  # type: ignore  # noqa: F401
    except ImportError:
        class _CursorWrapper:
            def __init__(self, cur: sqlite3.Cursor):
                self._cur = cur

            @property
            def lastrowid(self):
                return self._cur.lastrowid

            @property
            def rowcount(self):
                return self._cur.rowcount

            async def fetchone(self):
                return self._cur.fetchone()

            async def fetchall(self):
                return self._cur.fetchall()

        class _ConnWrapper:
            def __init__(self, path: str):
                self._path = path
                self._conn: sqlite3.Connection | None = None

            @property
            def row_factory(self):
                return self._conn.row_factory

            @row_factory.setter
            def row_factory(self, val):
                self._conn.row_factory = val

            async def __aenter__(self):
                self._conn = sqlite3.connect(self._path)
                return self

            async def __aexit__(self, exc_type, exc, tb):
                if self._conn:
                    self._conn.close()

            async def execute(self, sql, params=()):
                cur = self._conn.execute(sql, params)
                return _CursorWrapper(cur)

            async def executescript(self, script):
                self._conn.executescript(script)

            async def commit(self):
                self._conn.commit()

        shim = types.ModuleType("aiosqlite")
        shim.Row = sqlite3.Row
        shim.connect = lambda path: _ConnWrapper(path)
        sys.modules["aiosqlite"] = shim

import discord
from discord.ext import commands
from utils.database import Database
import utils.database as db_mod
import utils.bot_logger as bot_logger
import utils.shop_pricing as shop_pricing
import time
from cogs.bot_logs import BotLogsDashboardView, build_botlogs_embed
from cogs.games_extra import (
    Connect4View,
    DuelView,
    HangmanView,
    HighLowView,
    HotPotatoPassView,
    LobbyJoinView,
    MemoryView,
    MinesView,
    QuizPartyRoundView,
    SplitStealView,
    WordleView,
    WouldYouRatherView,
    calc_wpm,
    check_connect4_winner,
    evaluate_split_steal,
    format_hangman_word,
    is_valid_wordchain_word,
    score_wordle_guess,
)
from cogs.help import (
    COMMUNITY_GROUP_KEYS,
    MODULES,
    MODULE_ORDER,
    SHOP_GROUP_KEYS,
    HelpSelect,
    HelpView,
    build_module_embed,
    search_commands_everywhere,
)


def _mock_guild(guild_id: int = 999111222):
    guild = MagicMock(spec=discord.Guild)
    guild.id = guild_id
    guild.name = "Kyoka Test Guild"
    guild.icon = None
    guild.member_count = 42
    return guild


def _mock_member(uid: int = 1001, name: str = "Tester"):
    m = MagicMock(spec=discord.Member)
    m.id = uid
    m.name = name
    m.display_name = name
    m.mention = f"<@{uid}>"
    m.bot = False
    m.display_avatar = MagicMock()
    m.display_avatar.url = "https://example.com/avatar.png"
    m.__str__ = lambda self: name
    return m


class TestBotLogsAndDBUpgrades(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_kyoka.db")
        self.test_db = Database(sqlite_path=self.db_path)
        await self.test_db.init()
        self._orig_db_global = db_mod.db
        self._orig_logger_db = bot_logger.db
        self._orig_pricing_db = shop_pricing.db
        db_mod.db = self.test_db
        bot_logger.db = self.test_db
        shop_pricing.db = self.test_db

    async def asyncTearDown(self):
        db_mod.db = self._orig_db_global
        bot_logger.db = self._orig_logger_db
        shop_pricing.db = self._orig_pricing_db
        self.tmpdir.cleanup()

    async def test_bot_log_settings_and_dispatch(self):
        gid = 123456
        cfg = await self.test_db.get_bot_log_settings(gid)
        self.assertIsNone(cfg["log_channel_id"])
        self.assertTrue(cfg["enabled"])

        cfg = await self.test_db.set_bot_log_channel(gid, 777888)
        self.assertEqual(cfg["log_channel_id"], 777888)
        self.assertTrue(cfg["log_shop"])

        channel = MagicMock(spec=discord.TextChannel)
        channel.id = 777888
        channel.send = AsyncMock()

        guild = _mock_guild(gid)
        guild.get_channel.return_value = channel
        bot = MagicMock(spec=commands.Bot)
        bot.get_guild.return_value = guild
        bot.get_channel.return_value = channel

        ok = await bot_logger.send_bot_log(
            bot, guild, "shop", "Order #1", "Customer bought Nitro",
            actor=_mock_member(42, "Buyer"), fields=[("Total", "$5.00", True)]
        )
        self.assertTrue(ok)
        channel.send.assert_awaited_once()

        # Disable shop logs specifically -> should NOT send
        await self.test_db.set_bot_log_toggle(gid, "log_shop", False)
        ok2 = await bot_logger.send_bot_log(bot, guild, "shop", "Order #2", "Should be skipped")
        self.assertFalse(ok2)
        self.assertEqual(channel.send.await_count, 1)

        # Force flag overrides pause for setup confirmation
        ok3 = await bot_logger.send_bot_log(bot, guild, "shop", "Forced Log", "Setup ping", force=True)
        self.assertTrue(ok3)
        self.assertEqual(channel.send.await_count, 2)

        # Dashboard view fits Discord limits
        view = BotLogsDashboardView(cfg)
        self.assertGreaterEqual(len(view.children), 5)
        dash_embed = await build_botlogs_embed(guild, cfg)
        self.assertIn("777888", dash_embed.description)

        await self.test_db.reset_bot_log_settings(gid)
        reset_cfg = await self.test_db.get_bot_log_settings(gid)
        self.assertIsNone(reset_cfg["log_channel_id"])

    async def test_shop_enhancements_edit_search_wishlist_coupon_bundle(self):
        gid = 555666
        uid = 2002

        item_id = await self.test_db.add_shop_item(gid, "Nitro Monthly", "$5.00", "Subscriptions", "Instant gift link")
        wrong_guild = await self.test_db.update_shop_item(999, item_id, price="$1.00")
        self.assertFalse(wrong_guild)

        updated = await self.test_db.update_shop_item(gid, item_id, price="$4.50", description="Instant + Warranty")
        self.assertTrue(updated)
        item = await self.test_db.get_shop_item(item_id)
        self.assertEqual(item["price"], "$4.50")

        matches = await self.test_db.search_shop_items(gid, "Warranty")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["id"], item_id)

        # Wishlist
        await self.test_db.add_to_wishlist(gid, uid, item_id)
        wl = await self.test_db.get_wishlist(gid, uid)
        self.assertEqual(len(wl), 1)
        watchers = await self.test_db.get_item_wishlist_users(gid, "Nitro")
        self.assertIn(uid, watchers)
        await self.test_db.remove_from_wishlist(gid, uid, item_id)
        self.assertEqual(len(await self.test_db.get_wishlist(gid, uid)), 0)

        # Coupon & active coupon persistence
        await self.test_db.create_coupon(gid, "SAVE20", 20.0, max_uses=5)
        await self.test_db.set_active_coupon(gid, uid, "save20", 20.0)
        active = await self.test_db.get_active_coupon(gid, uid)
        self.assertIsNotNone(active)
        self.assertEqual(active["code"], "SAVE20")
        self.assertTrue(await self.test_db.use_coupon(gid, "SAVE20"))
        await self.test_db.clear_active_coupon(gid, uid)
        self.assertIsNone(await self.test_db.get_active_coupon(gid, uid))
        self.assertEqual(len(await self.test_db.list_coupons(gid)), 1)

        # Bundles
        bid = await self.test_db.add_shop_bundle(gid, "Starter Pack", "$10.00", "Nitro + 2x Boosts", "Save 30%")
        bundles = await self.test_db.get_shop_bundles(gid)
        self.assertEqual(len(bundles), 1)
        self.assertEqual((await self.test_db.get_shop_bundle(bid))["name"], "Starter Pack")
        self.assertTrue(await self.test_db.remove_shop_bundle(gid, bid))
        self.assertEqual(len(await self.test_db.get_shop_bundles(gid)), 0)

    async def test_shop_pro_features_and_pricing_engine(self):
        gid = 777888
        uid = 3003

        # 1. Flash sale active vs stopped
        await self.test_db.set_flash_sale(gid, 20.0, int(time.time()) + 3600, "Mega Weekend")
        sale = await self.test_db.get_active_flash_sale(gid)
        self.assertIsNotNone(sale)
        self.assertEqual(sale["percent"], 20.0)

        # 2. VIP Loyalty tier based on spend
        await self.test_db.upsert_loyalty_tier(gid, "Gold VIP", 50.0, 10.0, role_id=999)
        order = await self.test_db.create_shop_order(gid, uid, "Premium Pass", 1, 100.0, 1.0)
        await self.test_db.complete_order(order["order_id"], staff_id=1, txid="tx123")
        tier = await self.test_db.get_user_loyalty_tier(gid, uid)
        self.assertIsNotNone(tier)
        self.assertEqual(tier["tier_name"], "Gold VIP")

        # 3. Unified pricing: $100 base -> 20% flash ($80) -> 10% VIP ($72) -> 25% coupon ($54)
        await self.test_db.create_coupon(gid, "VIP25", 25.0, 10)
        await self.test_db.set_active_coupon(gid, uid, "VIP25", 25.0)
        pricing = await shop_pricing.calculate_order_pricing(gid, uid, 100.0, consume_coupon=True)
        self.assertAlmostEqual(pricing["final_usd"], 54.0, places=2)
        self.assertAlmostEqual(pricing["total_saved"], 46.0, places=2)
        # Coupon consumed
        self.assertIsNone(await self.test_db.get_active_coupon(gid, uid))

        await self.test_db.stop_flash_sale(gid)
        self.assertIsNone(await self.test_db.get_active_flash_sale(gid))

        # 4. Store Credit & Gift Cards
        code = await self.test_db.create_giftcard(gid, "KYOKA-TEST", 25.0, created_by=1)
        ok, amt, _ = await self.test_db.redeem_giftcard(gid, uid, code)
        self.assertTrue(ok)
        self.assertEqual(amt, 25.0)
        self.assertEqual(await self.test_db.get_store_credit(gid, uid), 25.0)
        ok_dup, _, _ = await self.test_db.redeem_giftcard(gid, uid, code)
        self.assertFalse(ok_dup)

        # 5. Mystery Boxes, Referrals & FAQs
        mbox_id = await self.test_db.add_mystery_box(gid, "Gold Box", 10.0, ["Nitro", "VIP"], "Loot!")
        self.assertEqual(len(await self.test_db.get_mystery_boxes(gid)), 1)
        self.assertTrue(await self.test_db.remove_mystery_box(gid, mbox_id))

        ok_self, _ = await self.test_db.register_referral(gid, uid, uid)
        self.assertFalse(ok_self)
        ok_ref, _ = await self.test_db.register_referral(gid, uid, 4004)
        self.assertTrue(ok_ref)
        self.assertEqual((await self.test_db.get_referral_stats(gid, 4004))["total_referred"], 1)

        fid = await self.test_db.add_shop_faq(gid, "Delivery?", "Instant via bot!")
        self.assertEqual(len(await self.test_db.get_shop_faqs(gid)), 1)
        self.assertTrue(await self.test_db.remove_shop_faq(gid, fid))


class TestGamesAndHelpSuite(unittest.IsolatedAsyncioTestCase):
    def test_connect4_winner_detection(self):
        # Empty board
        board = [[0] * 7 for _ in range(6)]
        self.assertFalse(check_connect4_winner(board, 1))

        # Horizontal
        b_h = [r[:] for r in board]
        for c in range(2, 6):
            b_h[5][c] = 1
        self.assertTrue(check_connect4_winner(b_h, 1))

        # Vertical
        b_v = [r[:] for r in board]
        for r in range(2, 6):
            b_v[r][3] = 2
        self.assertTrue(check_connect4_winner(b_v, 2))

        # Diagonal
        b_d = [r[:] for r in board]
        for i in range(4):
            b_d[2 + i][1 + i] = 1
        self.assertTrue(check_connect4_winner(b_d, 1))

    def test_wordle_and_hangman_logic(self):
        self.assertEqual(score_wordle_guess("CRANE", "CRANE"), "🟩🟩🟩🟩🟩")
        self.assertEqual(score_wordle_guess("ZZZZZ", "CRANE"), "⬛⬛⬛⬛⬛")
        # Duplicate letter only gets 1 yellow/green match when target only has 1 'A'
        hint = score_wordle_guess("AALII", "CRANE")
        self.assertEqual(hint.count("🟨") + hint.count("🟩"), 1)

        self.assertEqual(format_hangman_word("KYOKA", {"K", "A"}), "K \\_ \\_ K A")

        # Multiplayer helpers: Split/Steal, WordChain, WPM
        self.assertEqual(evaluate_split_steal("split", "split")[0], "split")
        self.assertEqual(evaluate_split_steal("steal", "split")[0], "p1_steal")
        self.assertEqual(evaluate_split_steal("split", "steal")[0], "p2_steal")
        self.assertEqual(evaluate_split_steal("steal", "steal")[0], "both_steal")

        ok_wc, w = is_valid_wordchain_word("apple", "A", {"ANT"})
        self.assertTrue(ok_wc)
        self.assertEqual(w, "APPLE")
        self.assertFalse(is_valid_wordchain_word("ant", "A", {"ANT"})[0])
        self.assertFalse(is_valid_wordchain_word("banana", "A", set())[0])
        self.assertGreater(calc_wpm("hello world speed test", 4.0), 40)

    async def test_game_views_instantiate_within_discord_limits(self):
        p1 = _mock_member(1, "Player1")
        p2 = _mock_member(2, "Player2")

        views = [
            Connect4View(p1, p2),
            MinesView(p1, 1, 100, 3),
            WordleView(p1, "CRANE"),
            HangmanView("KYOKA", "Bot"),
            HighLowView(p1, 1, 100),
            MemoryView(p1),
            DuelView(p1, p2, 1, 50),
            WouldYouRatherView("Option A", "Option B"),
            SplitStealView(p1, p2, 1, 100),
            LobbyJoinView("Hot Potato Lobby", p1),
            HotPotatoPassView(p1, [p1, p2]),
            QuizPartyRoundView(1, ["A", "B", "C", "D"], 1.0),
        ]
        for v in views:
            self.assertLessEqual(len(v.children), 25)
            embed = v.build_embed() if hasattr(v, "build_embed") else None
            if embed is not None:
                self.assertLessEqual(len(embed.description), 4096)

    def test_shop_pay_btn_not_duplicated(self):
        with open("cogs/shop.py", encoding="utf-8") as f:
            src = f.read()
        # Extract pay_btn method body
        m = re.search(r"async def pay_btn\(.*?(?=\n    @discord\.ui\.button)", src, re.S)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(0).count("interaction.response.send_message(embed=embed"), 1)

    async def test_help_completeness_and_view_limits(self):
        # 1. Verify every key in MODULE_ORDER exists in MODULES
        for k in MODULE_ORDER:
            self.assertIn(k, MODULES)

        # 2. Verify dropdown option counts obey Discord <= 25 limit
        self.assertLessEqual(len(SHOP_GROUP_KEYS) + 1, 25)  # +1 for Home option
        self.assertLessEqual(len(COMMUNITY_GROUP_KEYS), 25)

        # 3. Verify all module descriptions stay under 4096 embed limit
        for key in MODULES:
            em = build_module_embed(key, "Tester", "$")
            self.assertLessEqual(len(em.description), 4096)

        # 4. Verify HelpView instantiates cleanly with backward-compatible HelpSelect alias
        bot = MagicMock(spec=commands.Bot)
        bot.latency = 0.042
        bot.user = MagicMock()
        bot.user.id = 12345
        bot.user.name = "Kyoka Shop"
        bot.user.display_avatar = MagicMock()
        bot.user.display_avatar.url = "https://example.com/bot.png"
        bot.commands = set()
        bot.tree = MagicMock()
        bot.tree.get_commands.return_value = []

        hv = HelpView(bot, "Tester", "$")
        self.assertTrue(any(isinstance(c, HelpSelect) for c in hv.children))
        results = search_commands_everywhere(bot, "botlogs", "$")
        self.assertGreater(len(results), 0)

        # 5. AST check: every command in cogs/*.py must appear in Help MODULES
        listed_blob = "\n".join(sig.lower() for mod in MODULES.values() for sig, _ in mod["commands"])
        missing = []
        for path in sorted(glob.glob("cogs/*.py")):
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=path)
            for node in ast.walk(tree):
                if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)):
                    for dec in node.decorator_list:
                        s = ast.unparse(dec)
                        nm = re.search(r"name=[\x27\"]([^\x27\"]+)", s)
                        if not nm:
                            continue
                        cname = nm.group(1)
                        if "app_commands.command(" in s:
                            sig = "/" + cname
                        elif "commands.command(" in s or "commands.group(" in s:
                            sig = "$" + cname
                        else:
                            continue
                        if sig.lower() not in listed_blob:
                            missing.append((path, sig))
        self.assertEqual(missing, [], f"Commands missing from Help MODULES: {missing}")


if __name__ == "__main__":
    unittest.main()
