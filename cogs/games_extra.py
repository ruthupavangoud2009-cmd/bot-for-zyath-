import discord
from discord.ext import commands
import asyncio
import random
import time
from typing import Optional, List, Dict, Set, Tuple, Any
from utils.embeds import standard_embed, success_embed, error_embed, info_embed
from utils.database import db
from utils.bot_logger import send_bot_log
from cogs.gw_games import validate_minigame_prize, process_minigame_win, TRIVIA_QUESTIONS

# ==========================================
# WORD & QUESTION DATASETS
# ==========================================
WORDLE_WORDS = [
    "APPLE", "BRAVE", "CHAIR", "CRANE", "DIAMOND"[:5], "EAGLE", "FLAME", "GHOST",
    "HEART", "JOKER", "KNIGHT"[:5], "LIGHT", "MAGIC", "NOBLE", "OCEAN", "PEARL",
    "QUEST", "RADAR", "SHADOW"[:5], "SHARK", "SPARK", "STORM", "SWORD", "TIGER",
    "TOKEN", "TRUST", "VALUE", "VIPER", "WATCH", "WORLD", "ZEBRA", "BLAZE",
    "CYBER", "DRIFT", "EMBER", "FROST", "GLOBE", "LASER", "NINJA", "PRIZE",
]

HANGMAN_WORDS = [
    ("CRYPTOCURRENCY", "Finance"),
    ("LITECOIN", "Crypto"),
    ("DISCORD", "Platform"),
    ("DIAMOND", "Gemstone"),
    ("CHAMPION", "Gaming"),
    ("SECURITY", "Tech"),
    ("FIREWALL", "Tech"),
    ("KYOKA", "Bot"),
    ("GIVEAWAY", "Community"),
    ("VALORANT", "Gaming"),
    ("MINECRAFT", "Gaming"),
    ("SPEEDRUN", "Gaming"),
    ("MIDDLEMAN", "Trading"),
    ("BLOCKCHAIN", "Tech"),
    ("NITRO", "Perks"),
]

WYR_QUESTIONS = [
    ("Always win 50/50 coinflips", "Never lose a minigame streak"),
    ("Get $10,000 in free Nitro", "Get 1,000,000 economy coins in every server"),
    ("Only use dark mode forever", "Only use light mode forever"),
    ("Have super speed", "Have telekinesis"),
    ("Play one game forever with friends", "Play every game alone"),
    ("Receive instant delivery on every order", "Get 50% off every purchase forever"),
]

FASTTYPE_SENTENCES = [
    "kyoka shop delivers instant nitro and crypto deals every day",
    "speed typing champion wins the prize before anyone else notices",
    "never blink when the timer starts or someone steals the drop",
    "discord community nights are undefeated with fast multiplayer games",
    "type every single letter accurately to claim the crown first",
    "accuracy and lightning reflexes beat luck in every chat race",
]

EXTRA_QUIZ_QUESTIONS = [
    {"q": "Which port does HTTP traffic use by default?", "options": ["21", "80", "443", "8080"], "answer": 1},
    {"q": "What does 'LTC' stand for in cryptocurrency?", "options": ["LightToken", "Litecoin", "LinkCoin", "LedgerCoin"], "answer": 1},
    {"q": "Which planet is known as the Red Planet?", "options": ["Venus", "Mars", "Jupiter", "Saturn"], "answer": 1},
    {"q": "In Python, which keyword defines an asynchronous coroutine?", "options": ["await", "defer", "async", "yield"], "answer": 2},
    {"q": "How many squares are on a standard chessboard?", "options": ["48", "56", "64", "72"], "answer": 2},
]

HANGMAN_STAGES = [
    "```\n  +---+\n  |   |\n      |\n      |\n      |\n      |\n=========```",
    "```\n  +---+\n  |   |\n  O   |\n      |\n      |\n      |\n=========```",
    "```\n  +---+\n  |   |\n  O   |\n  |   |\n      |\n      |\n=========```",
    "```\n  +---+\n  |   |\n  O   |\n /|   |\n      |\n      |\n=========```",
    "```\n  +---+\n  |   |\n  O   |\n /|\\  |\n      |\n      |\n=========```",
    "```\n  +---+\n  |   |\n  O   |\n /|\\  |\n /    |\n      |\n=========```",
    "```\n  +---+\n  |   |\n  O   |\n /|\\  |\n / \\  |\n      |\n=========```",
]


# ==========================================
# PURE GAME LOGIC HELPERS (TESTABLE)
# ==========================================
def score_wordle_guess(guess: str, target: str) -> str:
    """Return a 5-emoji Wordle hint row (🟩 exact, 🟨 wrong spot, ⬛ miss)."""
    guess = guess.upper()
    target = target.upper()
    result = ["⬛"] * len(target)
    target_chars = list(target)

    # Pass 1: exact matches
    for i, ch in enumerate(guess):
        if i < len(target) and ch == target[i]:
            result[i] = "🟩"
            target_chars[i] = None

    # Pass 2: wrong-position matches
    for i, ch in enumerate(guess):
        if result[i] == "⬛" and ch in target_chars:
            result[i] = "🟨"
            target_chars[target_chars.index(ch)] = None

    return "".join(result)


def check_connect4_winner(board: List[List[int]], player: int) -> bool:
    """Check a 6x7 Connect 4 grid (rows=6, cols=7) for 4 in a row."""
    rows = len(board)
    cols = len(board[0]) if rows else 0

    # Horizontal
    for r in range(rows):
        for c in range(cols - 3):
            if all(board[r][c + i] == player for i in range(4)):
                return True
    # Vertical
    for r in range(rows - 3):
        for c in range(cols):
            if all(board[r + i][c] == player for i in range(4)):
                return True
    # Diagonal down-right
    for r in range(rows - 3):
        for c in range(cols - 3):
            if all(board[r + i][c + i] == player for i in range(4)):
                return True
    # Diagonal up-right
    for r in range(3, rows):
        for c in range(cols - 3):
            if all(board[r - i][c + i] == player for i in range(4)):
                return True
    return False


def format_hangman_word(word: str, guessed: Set[str]) -> str:
    return " ".join(ch if ch in guessed else "\\_" for ch in word)


def evaluate_split_steal(choice1: str, choice2: str) -> Tuple[str, str]:
    """Return outcome ('split', 'p1_steal', 'p2_steal', 'both_steal') and explanation."""
    c1, c2 = choice1.lower(), choice2.lower()
    if c1 == "split" and c2 == "split":
        return "split", "🤝 **BOTH SPLIT!** Both players share the pot 50/50!"
    if c1 == "steal" and c2 == "split":
        return "p1_steal", "😈 **BETRAYAL!** Player 1 stole the entire pot!"
    if c1 == "split" and c2 == "steal":
        return "p2_steal", "😈 **BETRAYAL!** Player 2 stole the entire pot!"
    return "both_steal", "💀 **GREED BACKFIRED!** Both chose Steal — nobody gets anything!"


def is_valid_wordchain_word(word: str, required_letter: str, used_words: Set[str]) -> Tuple[bool, str]:
    clean = word.strip().upper()
    if not clean.isalpha() or len(clean) < 3:
        return False, "Word must be at least 3 letters (A-Z only)."
    if required_letter and not clean.startswith(required_letter.upper()):
        return False, f"Must start with `{required_letter.upper()}`!"
    if clean in used_words:
        return False, f"`{clean}` was already used!"
    return True, clean


def calc_wpm(text: str, elapsed_seconds: float) -> int:
    secs = max(0.5, float(elapsed_seconds))
    words = len(text) / 5.0
    return int(round((words / secs) * 60.0))


# ==========================================
# 1. CONNECT 4 VIEW
# ==========================================
class Connect4Button(discord.ui.Button):
    def __init__(self, col: int, row: int):
        labels = ["1", "2", "3", "4", "5", "6", "7"]
        super().__init__(label=labels[col], style=discord.ButtonStyle.secondary, row=row)
        self.col = col

    async def callback(self, interaction: discord.Interaction):
        view: Connect4View = self.view
        await view.handle_drop(interaction, self.col)


class Connect4View(discord.ui.View):
    def __init__(
        self,
        p1: discord.Member,
        p2: discord.Member,
        prize: Optional[str] = None,
        bot=None,
    ):
        super().__init__(timeout=300)
        self.p1 = p1
        self.p2 = p2
        self.prize = prize
        self.bot = bot
        self.board = [[0 for _ in range(7)] for _ in range(6)]
        self.turn = 1
        self.over = False

        for c in range(7):
            self.add_item(Connect4Button(c, row=0 if c < 4 else 1))

    def render_board(self) -> str:
        symbols = {0: "⚫", 1: "🔴", 2: "🟡"}
        rows_str = ["".join(symbols[cell] for cell in row) for row in self.board]
        rows_str.append("1️⃣2️⃣3️⃣4️⃣5️⃣6️⃣7️⃣")
        return "\n".join(rows_str)

    def current_player(self) -> discord.Member:
        return self.p1 if self.turn == 1 else self.p2

    def build_embed(self, status_line: Optional[str] = None) -> discord.Embed:
        curr = self.current_player()
        disc = "🔴" if self.turn == 1 else "🟡"
        prize_line = f"\n🎁 **Prize:** `{self.prize}`" if self.prize else ""
        header = status_line or f"{disc} **Turn:** {curr.mention}"
        return standard_embed(
            title="🔴🟡 Connect Four",
            description=(
                f"🔴 {self.p1.mention} vs 🟡 {self.p2.mention}{prize_line}\n\n"
                f"{self.render_board()}\n\n{header}"
            ),
            color=0x57F287 if self.over else 0x5865F2,
        )

    async def handle_drop(self, interaction: discord.Interaction, col: int):
        if self.over:
            return await interaction.response.send_message("Game already finished!", ephemeral=True)
        expected = self.current_player()
        if interaction.user.id != expected.id:
            return await interaction.response.send_message(f"Wait your turn! It's {expected.mention}'s move.", ephemeral=True)

        placed_row = -1
        for r in range(5, -1, -1):
            if self.board[r][col] == 0:
                self.board[r][col] = self.turn
                placed_row = r
                break

        if placed_row == -1:
            return await interaction.response.send_message("That column is full! Pick another column.", ephemeral=True)

        if check_connect4_winner(self.board, self.turn):
            self.over = True
            for item in self.children:
                item.disabled = True
            reward_msg = await process_minigame_win(interaction.guild_id, expected, self.prize) if self.prize else None
            extra = f"\n💎 {reward_msg}" if reward_msg else ""
            await interaction.response.edit_message(
                embed=self.build_embed(f"🏆 **WINNER:** {expected.mention} got 4 in a row!{extra}"),
                view=self,
            )
            if self.bot and interaction.guild:
                await send_bot_log(
                    self.bot, interaction.guild, "games", "Connect 4 Winner",
                    f"{expected.mention} defeated {(self.p2 if expected == self.p1 else self.p1).mention}!",
                    actor=expected,
                )
            return

        if all(self.board[0][c] != 0 for c in range(7)):
            self.over = True
            for item in self.children:
                item.disabled = True
            return await interaction.response.edit_message(
                embed=self.build_embed("🤝 **DRAW!** The board is completely full."),
                view=self,
            )

        self.turn = 2 if self.turn == 1 else 1
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Forfeit", style=discord.ButtonStyle.danger, emoji="🏳️", row=2)
    async def forfeit_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in (self.p1.id, self.p2.id):
            return await interaction.response.send_message("Only players can forfeit!", ephemeral=True)
        self.over = True
        for item in self.children:
            item.disabled = True
        winner = self.p2 if interaction.user.id == self.p1.id else self.p1
        reward_msg = await process_minigame_win(interaction.guild_id, winner, self.prize) if self.prize else None
        extra = f"\n💎 {reward_msg}" if reward_msg else ""
        await interaction.response.edit_message(
            embed=self.build_embed(f"🏳️ {interaction.user.mention} forfeited! 🏆 Winner: {winner.mention}{extra}"),
            view=self,
        )


# ==========================================
# 2. MINESWEEPER CASINO GRID (4x5 = 20 TILES)
# ==========================================
class MinesTileButton(discord.ui.Button):
    def __init__(self, idx: int):
        super().__init__(label="❓", style=discord.ButtonStyle.secondary, row=idx // 5)
        self.idx = idx

    async def callback(self, interaction: discord.Interaction):
        await self.view.click_tile(interaction, self)


class MinesView(discord.ui.View):
    def __init__(self, player: discord.Member, guild_id: int, bet: int, bombs: int, bot=None):
        super().__init__(timeout=180)
        self.player = player
        self.guild_id = guild_id
        self.bet = bet
        self.bombs_count = bombs
        self.bot = bot
        self.bomb_indices = set(random.sample(range(20), bombs))
        self.revealed: Set[int] = set()
        self.over = False

        for i in range(20):
            self.add_item(MinesTileButton(i))

    def current_multiplier(self) -> float:
        safe_picks = len(self.revealed)
        if safe_picks == 0:
            return 1.0
        # Progressive fair multiplier based on bomb ratio
        mult = 1.0
        for step in range(safe_picks):
            remaining_tiles = 20 - step
            remaining_safe = 20 - self.bombs_count - step
            if remaining_safe > 0:
                mult *= (remaining_tiles / remaining_safe) * 0.96
        return round(max(1.0, mult), 2)

    def current_payout(self) -> int:
        return int(self.bet * self.current_multiplier()) if self.bet > 0 else 0

    def build_embed(self, status_text: Optional[str] = None) -> discord.Embed:
        mult = self.current_multiplier()
        payout_line = (
            f"💰 **Wager:** `{self.bet:,} coins` • **Multiplier:** `{mult:.2f}x` • **Cashout Value:** `{self.current_payout():,} coins`"
            if self.bet > 0
            else f"💎 **Safe Tiles Found:** `{len(self.revealed)}/{20 - self.bombs_count}` • **Multiplier:** `{mult:.2f}x`"
        )
        return standard_embed(
            title="💣 Mines • Tap Safe Gems, Avoid Bombs!",
            description=f"👤 **Player:** {self.player.mention} • 💣 **Bombs:** `{self.bombs_count}`\n{payout_line}\n\n{status_text or 'Pick a tile below or Cash Out anytime!'}",
            color=0x57F287 if not self.over else 0xED4245,
        )

    def _reveal_all(self):
        for item in self.children:
            if isinstance(item, MinesTileButton):
                item.disabled = True
                if item.idx in self.bomb_indices:
                    item.label = "💣"
                    item.style = discord.ButtonStyle.danger
                elif item.idx in self.revealed:
                    item.label = "💎"
                    item.style = discord.ButtonStyle.success
                else:
                    item.label = "⬜"
            else:
                item.disabled = True

    async def click_tile(self, interaction: discord.Interaction, btn: MinesTileButton):
        if interaction.user.id != self.player.id:
            return await interaction.response.send_message("Only the game host can click tiles!", ephemeral=True)
        if self.over or btn.idx in self.revealed:
            return

        if btn.idx in self.bomb_indices:
            self.over = True
            self._reveal_all()
            return await interaction.response.edit_message(
                embed=self.build_embed("💥 **BOOM!** You hit a bomb and lost the round!"),
                view=self,
            )

        self.revealed.add(btn.idx)
        btn.label = "💎"
        btn.style = discord.ButtonStyle.success
        btn.disabled = True

        # Auto-win if all safe tiles uncovered
        if len(self.revealed) >= (20 - self.bombs_count):
            await self._finish_cashout(interaction, auto=True)
            return

        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def _finish_cashout(self, interaction: discord.Interaction, auto: bool = False):
        self.over = True
        payout = self.current_payout()
        self._reveal_all()
        if self.bet > 0 and payout > 0:
            eco = await db.get_economy(self.guild_id, self.player.id)
            await db.update_economy(self.guild_id, self.player.id, wallet=eco["wallet"] + payout)
        msg = (
            f"🏆 **{'PERFECT CLEAR' if auto else 'CASHED OUT'}!** Won **`{payout:,}` coins** (`{self.current_multiplier():.2f}x`)!"
            if self.bet > 0
            else f"🏆 **{'PERFECT CLEAR' if auto else 'CASHED OUT'}!** Cleared `{len(self.revealed)}` safe gems (`{self.current_multiplier():.2f}x`)!"
        )
        embed = self.build_embed(msg)
        embed.color = 0x57F287
        await interaction.response.edit_message(embed=embed, view=self)
        if self.bot and interaction.guild:
            await send_bot_log(self.bot, interaction.guild, "games", "Mines Cashout", f"{self.player.mention}: {msg}", actor=self.player)

    @discord.ui.button(label="💰 Cash Out", style=discord.ButtonStyle.success, row=4)
    async def cashout_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.player.id:
            return await interaction.response.send_message("Only the player can cash out!", ephemeral=True)
        if not self.revealed:
            return await interaction.response.send_message("Reveal at least 1 safe gem before cashing out!", ephemeral=True)
        await self._finish_cashout(interaction)


# ==========================================
# 3. WORDLE VIEW & MODAL
# ==========================================
class WordleGuessModal(discord.ui.Modal, title="🟩 Wordle • Enter 5-Letter Word"):
    word_input = discord.ui.TextInput(
        label="5-Letter English Word",
        placeholder="e.g. SPARK",
        min_length=5,
        max_length=5,
        required=True,
    )

    def __init__(self, view: "WordleView"):
        super().__init__()
        self.word_view = view

    async def on_submit(self, interaction: discord.Interaction):
        guess = self.word_input.value.strip().upper()
        if not guess.isalpha() or len(guess) != 5:
            return await interaction.response.send_message(embed=error_embed("Invalid Word", "Enter exactly 5 letters (A-Z)."), ephemeral=True)
        await self.word_view.submit_guess(interaction, guess)


class WordleView(discord.ui.View):
    def __init__(self, owner: discord.Member, target: str, prize: Optional[str] = None, bot=None):
        super().__init__(timeout=300)
        self.owner = owner
        self.target = target.upper()
        self.prize = prize
        self.bot = bot
        self.guesses: List[Tuple[str, str]] = []
        self.over = False

    def build_embed(self, footer_msg: Optional[str] = None) -> discord.Embed:
        rows = [f"{hint}  `{guess}`" for guess, hint in self.guesses]
        while len(rows) < 6:
            rows.append("⬜⬜⬜⬜⬜  `     `")
        prize_line = f"🎁 **Prize:** `{self.prize}`\n" if self.prize else ""
        status = footer_msg or f"Click **Enter Guess** ({6 - len(self.guesses)} tries left)"
        return standard_embed(
            title="🟩 Kyoka Wordle (5 Letters)",
            description=f"👤 **Player:** {self.owner.mention} • {prize_line}\n" + "\n".join(rows) + f"\n\n{status}",
            color=0x57F287 if self.over else 0x5865F2,
        )

    async def submit_guess(self, interaction: discord.Interaction, guess: str):
        if self.over:
            return await interaction.response.send_message("Game already ended.", ephemeral=True)
        hint = score_wordle_guess(guess, self.target)
        self.guesses.append((guess, hint))

        if guess == self.target:
            self.over = True
            self.guess_btn.disabled = True
            reward_msg = await process_minigame_win(interaction.guild_id, interaction.user, self.prize) if self.prize else None
            extra = f"\n💎 {reward_msg}" if reward_msg else ""
            await interaction.response.edit_message(
                embed=self.build_embed(f"🏆 **SOLVED in {len(self.guesses)}/6!** Word: **{self.target}**{extra}"),
                view=self,
            )
            if self.bot and interaction.guild:
                await send_bot_log(self.bot, interaction.guild, "games", "Wordle Solved", f"{interaction.user.mention} solved `{self.target}` in {len(self.guesses)} tries!", actor=interaction.user)
            return

        if len(self.guesses) >= 6:
            self.over = True
            self.guess_btn.disabled = True
            embed = self.build_embed(f"💀 **Out of tries!** The word was **{self.target}**.")
            embed.color = 0xED4245
            return await interaction.response.edit_message(embed=embed, view=self)

        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Enter Guess", style=discord.ButtonStyle.primary, emoji="🔤")
    async def guess_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.owner.id and not self.prize:
            return await interaction.response.send_message("Start your own Wordle with `$wordle`!", ephemeral=True)
        await interaction.response.send_modal(WordleGuessModal(self))


# ==========================================
# 4. HANGMAN VIEW & MODALS
# ==========================================
class HangmanLetterModal(discord.ui.Modal, title="🔤 Guess a Letter"):
    letter = discord.ui.TextInput(label="Single Letter (A-Z)", max_length=1, min_length=1, required=True)

    def __init__(self, view: "HangmanView"):
        super().__init__()
        self.hm_view = view

    async def on_submit(self, interaction: discord.Interaction):
        ch = self.letter.value.strip().upper()
        if not ch.isalpha():
            return await interaction.response.send_message("Enter a single A-Z letter.", ephemeral=True)
        await self.hm_view.guess_letter(interaction, ch)


class HangmanSolveModal(discord.ui.Modal, title="💡 Solve Full Word"):
    word = discord.ui.TextInput(label="Full Word Guess", max_length=40, required=True)

    def __init__(self, view: "HangmanView"):
        super().__init__()
        self.hm_view = view

    async def on_submit(self, interaction: discord.Interaction):
        await self.hm_view.guess_word(interaction, self.word.value.strip().upper())


class HangmanView(discord.ui.View):
    def __init__(self, word: str, category: str, prize: Optional[str] = None, bot=None):
        super().__init__(timeout=300)
        self.word = word.upper()
        self.category = category
        self.prize = prize
        self.bot = bot
        self.guessed: Set[str] = set()
        self.mistakes = 0
        self.max_mistakes = len(HANGMAN_STAGES) - 1
        self.over = False

    def build_embed(self, status: Optional[str] = None) -> discord.Embed:
        stage = HANGMAN_STAGES[min(self.mistakes, self.max_mistakes)]
        masked = format_hangman_word(self.word, self.guessed)
        tried = ", ".join(sorted(self.guessed)) if self.guessed else "None"
        prize_line = f"🎁 **Prize:** `{self.prize}`\n" if self.prize else ""
        return standard_embed(
            title=f"🪢 Hangman • Category: {self.category}",
            description=(
                f"{prize_line}{stage}\n"
                f"🔤 **Word:** {masked}\n"
                f"📝 **Guessed:** `{tried}` • **Lives Left:** `{self.max_mistakes - self.mistakes}`\n\n"
                f"{status or 'Click **Guess Letter** or **Solve Word** below!'}"
            ),
            color=0x57F287 if self.over and self.mistakes < self.max_mistakes else (0xED4245 if self.over else 0x5865F2),
        )

    async def _win(self, interaction: discord.Interaction):
        self.over = True
        self.guessed.update(self.word)
        for c in self.children:
            c.disabled = True
        reward_msg = await process_minigame_win(interaction.guild_id, interaction.user, self.prize) if self.prize else None
        extra = f"\n💎 {reward_msg}" if reward_msg else ""
        await interaction.response.edit_message(embed=self.build_embed(f"🏆 **WON by {interaction.user.mention}!** Word: **{self.word}**{extra}"), view=self)
        if self.bot and interaction.guild:
            await send_bot_log(self.bot, interaction.guild, "games", "Hangman Winner", f"{interaction.user.mention} solved `{self.word}`!", actor=interaction.user)

    async def _lose(self, interaction: discord.Interaction):
        self.over = True
        for c in self.children:
            c.disabled = True
        await interaction.response.edit_message(embed=self.build_embed(f"💀 **GAME OVER!** The word was **{self.word}**."), view=self)

    async def guess_letter(self, interaction: discord.Interaction, ch: str):
        if self.over:
            return await interaction.response.send_message("Game already finished!", ephemeral=True)
        if ch in self.guessed:
            return await interaction.response.send_message(f"`{ch}` was already guessed!", ephemeral=True)
        self.guessed.add(ch)
        if ch not in self.word:
            self.mistakes += 1
        if all(c in self.guessed for c in self.word):
            return await self._win(interaction)
        if self.mistakes >= self.max_mistakes:
            return await self._lose(interaction)
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def guess_word(self, interaction: discord.Interaction, attempt: str):
        if self.over:
            return await interaction.response.send_message("Game already finished!", ephemeral=True)
        if attempt == self.word:
            return await self._win(interaction)
        self.mistakes += 1
        if self.mistakes >= self.max_mistakes:
            return await self._lose(interaction)
        await interaction.response.edit_message(embed=self.build_embed(f"❌ `{attempt}` is wrong!"), view=self)

    @discord.ui.button(label="Guess Letter", style=discord.ButtonStyle.primary, emoji="🔤")
    async def letter_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(HangmanLetterModal(self))

    @discord.ui.button(label="Solve Word", style=discord.ButtonStyle.success, emoji="💡")
    async def solve_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(HangmanSolveModal(self))


# ==========================================
# 5. HIGH-LOW CARD STREAK
# ==========================================
class HighLowView(discord.ui.View):
    def __init__(self, player: discord.Member, guild_id: int, bet: int, bot=None):
        super().__init__(timeout=120)
        self.player = player
        self.guild_id = guild_id
        self.bet = bet
        self.bot = bot
        self.current = random.randint(2, 13)
        self.streak = 0
        self.over = False

    @staticmethod
    def _card_label(val: int) -> str:
        names = {11: "Jack (11)", 12: "Queen (12)", 13: "King (13)", 14: "Ace (14)"}
        return names.get(val, str(val))

    def multiplier(self) -> float:
        return round(1.0 + self.streak * 0.35, 2)

    def build_embed(self, msg: Optional[str] = None) -> discord.Embed:
        wager_str = f"💰 **Wager:** `{self.bet:,} coins` • **Payout:** `{int(self.bet * self.multiplier()):,} coins`" if self.bet > 0 else f"🔥 **Streak:** `{self.streak}`"
        return standard_embed(
            title="🃏 High-Low Streak (Cards 2–14)",
            description=(
                f"👤 **Player:** {self.player.mention}\n{wager_str} (`{self.multiplier():.2f}x`)\n\n"
                f"🎴 **Current Card:** **`{self._card_label(self.current)}`**\n\n"
                f"{msg or 'Will the next card be **Higher**, **Lower**, or **Cash Out**?'}"
            ),
            color=0x5865F2 if not self.over else 0x2ECC71,
        )

    async def _guess(self, interaction: discord.Interaction, higher: bool):
        if interaction.user.id != self.player.id:
            return await interaction.response.send_message("Only the host player can play!", ephemeral=True)
        if self.over:
            return
        nxt = random.randint(2, 14)
        while nxt == self.current:
            nxt = random.randint(2, 14)
        won = (nxt > self.current) if higher else (nxt < self.current)
        prev_label = self._card_label(self.current)
        self.current = nxt
        if won:
            self.streak += 1
            await interaction.response.edit_message(
                embed=self.build_embed(f"✅ Correct! `{prev_label}` ➔ `{self._card_label(nxt)}`! Streak: **{self.streak}**"),
                view=self,
            )
        else:
            self.over = True
            for c in self.children:
                c.disabled = True
            embed = self.build_embed(f"❌ Bust! `{prev_label}` ➔ `{self._card_label(nxt)}` ended your `{self.streak}` streak.")
            embed.color = 0xED4245
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Higher", style=discord.ButtonStyle.success, emoji="⬆️")
    async def higher_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._guess(interaction, True)

    @discord.ui.button(label="Lower", style=discord.ButtonStyle.danger, emoji="⬇️")
    async def lower_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._guess(interaction, False)

    @discord.ui.button(label="Cash Out", style=discord.ButtonStyle.primary, emoji="💰")
    async def cash_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.player.id:
            return await interaction.response.send_message("Only the player can cash out!", ephemeral=True)
        if self.streak == 0:
            return await interaction.response.send_message("Win at least 1 card first before cashing out!", ephemeral=True)
        self.over = True
        for c in self.children:
            c.disabled = True
        payout = int(self.bet * self.multiplier()) if self.bet > 0 else 0
        if payout > 0:
            eco = await db.get_economy(self.guild_id, self.player.id)
            await db.update_economy(self.guild_id, self.player.id, wallet=eco["wallet"] + payout)
        note = f"🏆 Cashed out **`{payout:,}` coins** (`{self.multiplier():.2f}x`)!" if payout > 0 else f"🏆 Finished with a **{self.streak}** streak!"
        await interaction.response.edit_message(embed=self.build_embed(note), view=self)
        if self.bot and interaction.guild:
            await send_bot_log(self.bot, interaction.guild, "games", "High-Low Win", f"{self.player.mention}: {note}", actor=self.player)


# ==========================================
# 6. MEMORY PAIR MATCH (4x4)
# ==========================================
class MemoryCardButton(discord.ui.Button):
    def __init__(self, idx: int):
        super().__init__(label="❔", style=discord.ButtonStyle.secondary, row=idx // 4)
        self.idx = idx

    async def callback(self, interaction: discord.Interaction):
        await self.view.flip_card(interaction, self)


class MemoryView(discord.ui.View):
    def __init__(self, player: discord.Member, bot=None):
        super().__init__(timeout=240)
        self.player = player
        self.bot = bot
        emojis = ["🔥", "💎", "👑", "⚡", "🐉", "🎮", "🪙", "🌟"] * 2
        random.shuffle(emojis)
        self.cards = emojis
        self.matched: Set[int] = set()
        self.open_pair: List[int] = []
        self.moves = 0
        for i in range(16):
            self.add_item(MemoryCardButton(i))

    def _sync_buttons(self):
        all_done = len(self.matched) == 16
        for item in self.children:
            if isinstance(item, MemoryCardButton):
                if item.idx in self.matched:
                    item.label = self.cards[item.idx]
                    item.style = discord.ButtonStyle.success
                    item.disabled = True
                elif item.idx in self.open_pair:
                    item.label = self.cards[item.idx]
                    item.style = discord.ButtonStyle.primary
                    item.disabled = False
                else:
                    item.label = "❔"
                    item.style = discord.ButtonStyle.secondary
                    item.disabled = all_done

    async def flip_card(self, interaction: discord.Interaction, btn: MemoryCardButton):
        if interaction.user.id != self.player.id:
            return await interaction.response.send_message("Start your own board with `$memory`!", ephemeral=True)
        if btn.idx in self.matched or btn.idx in self.open_pair:
            return

        if len(self.open_pair) == 2:
            self.open_pair = [btn.idx]
            status = "Pick a second card!"
        elif len(self.open_pair) == 1:
            first = self.open_pair[0]
            self.moves += 1
            if self.cards[first] == self.cards[btn.idx]:
                self.matched.update([first, btn.idx])
                self.open_pair = []
                status = f"✅ Matched {self.cards[first]}!"
            else:
                self.open_pair = [first, btn.idx]
                status = f"❌ Not a match ({self.cards[first]} vs {self.cards[btn.idx]}). Pick next card!"
        else:
            self.open_pair = [btn.idx]
            status = "Pick a second card!"

        self._sync_buttons()
        won = len(self.matched) == 16
        if won:
            status = f"🏆 **ALL 8 PAIRS FOUND in {self.moves} moves!**"
            if self.bot and interaction.guild:
                await send_bot_log(self.bot, interaction.guild, "games", "Memory Game Cleared", f"{self.player.mention} finished in {self.moves} moves!", actor=self.player)

        embed = standard_embed(
            title="🧠 Emoji Memory Match (4x4)",
            description=f"👤 **Player:** {self.player.mention} • **Pairs:** `{len(self.matched)//2}/8` • **Moves:** `{self.moves}`\n\n{status}",
            color=0x57F287 if won else 0x5865F2,
        )
        await interaction.response.edit_message(embed=embed, view=self)


# ==========================================
# 7. PVP DUEL BATTLE
# ==========================================
class DuelView(discord.ui.View):
    def __init__(self, p1: discord.Member, p2: discord.Member, guild_id: int, bet: int, bot=None):
        super().__init__(timeout=240)
        self.p1 = p1
        self.p2 = p2
        self.guild_id = guild_id
        self.bet = bet
        self.bot = bot
        self.hp = {p1.id: 100, p2.id: 100}
        self.shield = {p1.id: False, p2.id: False}
        self.turn_uid = p1.id
        self.over = False
        self.last_log = "The arena gates open! Fight!"

    def _bar(self, hp: int) -> str:
        blocks = max(0, min(10, round(hp / 10)))
        return "🟩" * blocks + "⬛" * (10 - blocks) + f" `{hp}/100 HP`"

    def build_embed(self, status_override: Optional[str] = None) -> discord.Embed:
        curr = self.p1 if self.turn_uid == self.p1.id else self.p2
        pot = f" • 💰 **Pot:** `{self.bet * 2:,} coins`" if self.bet > 0 else ""
        return standard_embed(
            title=f"⚔️ PvP Arena • {self.p1.display_name} vs {self.p2.display_name}",
            description=(
                f"🔴 {self.p1.mention}: {self._bar(self.hp[self.p1.id])}\n"
                f"🔵 {self.p2.mention}: {self._bar(self.hp[self.p2.id])}{pot}\n\n"
                f"📜 **Action:** {self.last_log}\n"
                f"{status_override or f'⚡ **Turn:** {curr.mention}'}"
            ),
            color=0x57F287 if self.over else 0xE91E63,
        )

    async def _take_turn(self, interaction: discord.Interaction, move: str):
        if self.over:
            return await interaction.response.send_message("Duel already ended.", ephemeral=True)
        if interaction.user.id != self.turn_uid:
            return await interaction.response.send_message("Not your turn!", ephemeral=True)
        attacker = interaction.user
        defender = self.p2 if attacker.id == self.p1.id else self.p1

        if move == "attack":
            dmg = random.randint(15, 28)
            if self.shield[defender.id]:
                dmg = max(5, dmg // 2)
                self.shield[defender.id] = False
            self.hp[defender.id] = max(0, self.hp[defender.id] - dmg)
            self.last_log = f"{attacker.mention} slashed {defender.mention} for **{dmg} DMG**!"
        elif move == "special":
            if random.random() < 0.65:
                dmg = random.randint(28, 42)
                if self.shield[defender.id]:
                    dmg = max(10, dmg // 2)
                    self.shield[defender.id] = False
                self.hp[defender.id] = max(0, self.hp[defender.id] - dmg)
                self.last_log = f"⚡ **CRITICAL HIT!** {attacker.mention} blasted {defender.mention} for **{dmg} DMG**!"
            else:
                self.last_log = f"💨 {attacker.mention}'s Special Attack missed!"
        elif move == "defend":
            self.shield[attacker.id] = True
            self.last_log = f"🛡️ {attacker.mention} raised a shield (50% damage reduction)!"
        elif move == "heal":
            heal = random.randint(14, 24)
            self.hp[attacker.id] = min(100, self.hp[attacker.id] + heal)
            self.last_log = f"💖 {attacker.mention} restored **+{heal} HP**!"

        if self.hp[defender.id] <= 0:
            self.over = True
            for c in self.children:
                c.disabled = True
            pot = self.bet * 2
            if pot > 0:
                eco = await db.get_economy(self.guild_id, attacker.id)
                await db.update_economy(self.guild_id, attacker.id, wallet=eco["wallet"] + pot)
            win_txt = f"🏆 **{attacker.mention} WINS THE DUEL{f' (+{pot:,} coins)' if pot > 0 else ''}!**"
            await interaction.response.edit_message(embed=self.build_embed(win_txt), view=self)
            if self.bot and interaction.guild:
                await send_bot_log(self.bot, interaction.guild, "games", "PvP Duel Winner", f"{attacker.mention} defeated {defender.mention}!", actor=attacker)
            return

        self.turn_uid = defender.id
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Attack", style=discord.ButtonStyle.danger, emoji="⚔️")
    async def atk_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._take_turn(interaction, "attack")

    @discord.ui.button(label="Special (Risky)", style=discord.ButtonStyle.primary, emoji="⚡")
    async def spec_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._take_turn(interaction, "special")

    @discord.ui.button(label="Defend", style=discord.ButtonStyle.secondary, emoji="🛡️")
    async def def_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._take_turn(interaction, "defend")

    @discord.ui.button(label="Heal", style=discord.ButtonStyle.success, emoji="💖")
    async def heal_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._take_turn(interaction, "heal")


# ==========================================
# 8. WOULD YOU RATHER POLL VIEW
# ==========================================
class WouldYouRatherView(discord.ui.View):
    def __init__(self, opt_a: str, opt_b: str):
        super().__init__(timeout=300)
        self.opt_a = opt_a
        self.opt_b = opt_b
        self.votes: Dict[int, str] = {}

    def build_embed(self) -> discord.Embed:
        a_votes = sum(1 for v in self.votes.values() if v == "A")
        b_votes = sum(1 for v in self.votes.values() if v == "B")
        total = max(1, a_votes + b_votes)
        return standard_embed(
            title="🤔 Would You Rather...",
            description=(
                f"🅰️ **{self.opt_a}**\n└ `{a_votes} votes ({round(a_votes/total*100)}%)`\n\n"
                f"🅱️ **{self.opt_b}**\n└ `{b_votes} votes ({round(b_votes/total*100)}%)`"
            ),
            color=0x5865F2,
        )

    @discord.ui.button(label="Option A", style=discord.ButtonStyle.primary, emoji="🅰️")
    async def vote_a(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.votes[interaction.user.id] = "A"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Option B", style=discord.ButtonStyle.success, emoji="🅱️")
    async def vote_b(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.votes[interaction.user.id] = "B"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


# ==========================================
# 9. MULTIPLAYER: SPLIT OR STEAL PVP
# ==========================================
class SplitStealView(discord.ui.View):
    def __init__(self, p1: discord.Member, p2: discord.Member, guild_id: int, bet: int, bot=None):
        super().__init__(timeout=120)
        self.p1 = p1
        self.p2 = p2
        self.guild_id = guild_id
        self.bet = bet
        self.bot = bot
        self.choices: Dict[int, str] = {}
        self.over = False

    def build_embed(self, outcome_text: Optional[str] = None) -> discord.Embed:
        p1_stat = "✅ Locked In" if self.p1.id in self.choices else "⏳ Choosing..."
        p2_stat = "✅ Locked In" if self.p2.id in self.choices else "⏳ Choosing..."
        pot_str = f"💰 **Total Pot:** `{self.bet * 2:,} coins`" if self.bet > 0 else "🏆 **Bragging Rights Match**"
        body = (
            f"👤 {self.p1.mention}: `{p1_stat}`\n"
            f"👤 {self.p2.mention}: `{p2_stat}`\n"
            f"{pot_str}\n\n"
            f"{outcome_text or 'Both players secretly pick **Split** or **Steal**! If both Steal, everyone loses!'}"
        )
        return standard_embed(title="😈 Split or Steal", description=body, color=0x57F287 if self.over else 0xFEE75C)

    async def _pick(self, interaction: discord.Interaction, choice: str):
        if self.over:
            return await interaction.response.send_message("Game already finished!", ephemeral=True)
        uid = interaction.user.id
        if uid not in (self.p1.id, self.p2.id):
            return await interaction.response.send_message("Only the two duelists can pick!", ephemeral=True)
        if uid in self.choices:
            return await interaction.response.send_message(f"You already locked in **{self.choices[uid].title()}**!", ephemeral=True)

        self.choices[uid] = choice
        if len(self.choices) < 2:
            await interaction.response.edit_message(embed=self.build_embed(), view=self)
            return await interaction.followup.send(f"🔒 Secret choice locked: **{choice.title()}**!", ephemeral=True)

        self.over = True
        for c in self.children:
            c.disabled = True
        outcome, summary = evaluate_split_steal(self.choices[self.p1.id], self.choices[self.p2.id])
        pot = self.bet * 2
        if pot > 0:
            if outcome == "split":
                for p in (self.p1, self.p2):
                    eco = await db.get_economy(self.guild_id, p.id)
                    await db.update_economy(self.guild_id, p.id, wallet=eco["wallet"] + self.bet)
            elif outcome == "p1_steal":
                eco = await db.get_economy(self.guild_id, self.p1.id)
                await db.update_economy(self.guild_id, self.p1.id, wallet=eco["wallet"] + pot)
            elif outcome == "p2_steal":
                eco = await db.get_economy(self.guild_id, self.p2.id)
                await db.update_economy(self.guild_id, self.p2.id, wallet=eco["wallet"] + pot)

        reveal = (
            f"🔓 **{self.p1.display_name}:** `{self.choices[self.p1.id].upper()}`\n"
            f"🔓 **{self.p2.display_name}:** `{self.choices[self.p2.id].upper()}`\n\n{summary}"
        )
        await interaction.response.edit_message(embed=self.build_embed(reveal), view=self)
        if self.bot and interaction.guild:
            await send_bot_log(self.bot, interaction.guild, "games", "Split or Steal Finished", f"{self.p1.mention} vs {self.p2.mention}: {outcome}", actor=interaction.user)

    @discord.ui.button(label="Split", style=discord.ButtonStyle.success, emoji="🤝")
    async def split_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._pick(interaction, "split")

    @discord.ui.button(label="Steal", style=discord.ButtonStyle.danger, emoji="😈")
    async def steal_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._pick(interaction, "steal")


# ==========================================
# 10. MULTIPLAYER: HOT POTATO LOBBY & PASS VIEW
# ==========================================
class LobbyJoinView(discord.ui.View):
    def __init__(self, title: str, host: discord.Member, min_players: int = 2, timeout_secs: int = 20):
        super().__init__(timeout=timeout_secs)
        self.title = title
        self.host = host
        self.min_players = min_players
        self.players: List[discord.Member] = [host]
        self.started_early = False

    def build_embed(self, seconds_left: int = 20) -> discord.Embed:
        roster = ", ".join(p.mention for p in self.players)
        return standard_embed(
            title=self.title,
            description=(
                f"👑 **Host:** {self.host.mention}\n"
                f"👥 **Players ({len(self.players)}):** {roster}\n\n"
                f"Click **Join Game** below! Starting in ~{seconds_left}s..."
            ),
            color=0x5865F2,
        )

    @discord.ui.button(label="Join Game", style=discord.ButtonStyle.success, emoji="🙋")
    async def join_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if any(p.id == interaction.user.id for p in self.players):
            return await interaction.response.send_message("You are already in the lobby!", ephemeral=True)
        if len(self.players) >= 20:
            return await interaction.response.send_message("Lobby is full (max 20 players)!", ephemeral=True)
        self.players.append(interaction.user)
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


class HotPotatoPassView(discord.ui.View):
    def __init__(self, holder: discord.Member, alive: List[discord.Member]):
        super().__init__(timeout=30)
        self.holder = holder
        self.alive = alive
        self.passed = asyncio.Event()
        self.next_holder: Optional[discord.Member] = None

    @discord.ui.button(label="💣 Pass the Potato!", style=discord.ButtonStyle.danger, emoji="🥔")
    async def pass_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.holder.id:
            return await interaction.response.send_message(f"Only {self.holder.mention} holds the potato right now!", ephemeral=True)
        candidates = [p for p in self.alive if p.id != self.holder.id]
        if not candidates:
            return
        self.next_holder = random.choice(candidates)
        button.disabled = True
        await interaction.response.edit_message(
            embed=standard_embed(
                title="🥔 Potato Passed!",
                description=f"{self.holder.mention} tossed the ticking potato to {self.next_holder.mention}!!",
                color=0xFEE75C,
            ),
            view=self,
        )
        self.passed.set()


# ==========================================
# 11. MULTIPLAYER: QUIZ PARTY ROUND VIEW
# ==========================================
class QuizPartyRoundView(discord.ui.View):
    def __init__(self, correct_idx: int, options: List[str], started_at: float):
        super().__init__(timeout=20)
        self.correct_idx = correct_idx
        self.started_at = started_at
        self.answered: Dict[int, int] = {}
        self.earned_points: Dict[int, int] = {}
        labels = ["🇦", "🇧", "🇨", "🇩"]
        for i, opt in enumerate(options[:4]):
            btn = discord.ui.Button(label=f"{opt[:70]}", style=discord.ButtonStyle.secondary, emoji=labels[i], row=i // 2)
            btn.callback = self._make_cb(i)
            self.add_item(btn)

    def _make_cb(self, idx: int):
        async def cb(interaction: discord.Interaction):
            uid = interaction.user.id
            if uid in self.answered:
                return await interaction.response.send_message("You already locked your answer for this round!", ephemeral=True)
            self.answered[uid] = idx
            if idx == self.correct_idx:
                elapsed = max(0.0, time.monotonic() - self.started_at)
                bonus = max(0, int((12.0 - elapsed) * 5))
                pts = 100 + bonus
                self.earned_points[uid] = pts
                await interaction.response.send_message(f"✅ Answer locked! (`+{pts}` pts if time settles)", ephemeral=True)
            else:
                self.earned_points[uid] = 0
                await interaction.response.send_message("🔒 Answer locked!", ephemeral=True)
        return cb


# ==========================================
# COG COMMANDS
# ==========================================
class GamesExtra(commands.Cog):
    """Interactive arcade, strategy, casino & multiplayer party minigames."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.active_guess_party: Dict[int, Dict[str, Any]] = {}
        self.active_fasttype: Dict[int, Dict[str, Any]] = {}
        self.active_wordchain: Dict[int, Dict[str, Any]] = {}

    @commands.command(name="connect4", aliases=["c4", "fourinarow"], help="Challenge someone to Connect Four! E.g. $connect4 @user [prize]")
    async def connect4_cmd(self, ctx: commands.Context, opponent: discord.Member, *, prize: Optional[str] = None):
        if opponent.bot or opponent.id == ctx.author.id:
            return await ctx.send(embed=error_embed("Invalid Opponent", "Challenge another human member!"))
        if prize and not await validate_minigame_prize(ctx, prize):
            return
        view = Connect4View(ctx.author, opponent, prize=prize, bot=self.bot)
        await ctx.send(embed=view.build_embed(), view=view)

    @commands.command(name="mines", aliases=["minefield", "minesweeper"], help="Play interactive Mines grid! E.g. $mines [bet] [bombs]")
    async def mines_cmd(self, ctx: commands.Context, bet: int = 0, bombs: int = 3):
        bombs = max(1, min(bombs, 10))
        if bet < 0:
            bet = 0
        if bet > 0:
            eco = await db.get_economy(ctx.guild.id, ctx.author.id)
            if eco["wallet"] < bet:
                return await ctx.send(embed=error_embed("Insufficient Coins", f"You only have `{eco['wallet']:,}` coins in your wallet."))
            await db.update_economy(ctx.guild.id, ctx.author.id, wallet=eco["wallet"] - bet)
        view = MinesView(ctx.author, ctx.guild.id, bet, bombs, bot=self.bot)
        await ctx.send(embed=view.build_embed(), view=view)

    @commands.command(name="wordle", aliases=["wordguess"], help="Play classic 5-letter Wordle! E.g. $wordle [prize]")
    async def wordle_cmd(self, ctx: commands.Context, *, prize: Optional[str] = None):
        if prize and not await validate_minigame_prize(ctx, prize):
            return
        target = random.choice(WORDLE_WORDS)
        view = WordleView(ctx.author, target, prize=prize, bot=self.bot)
        await ctx.send(embed=view.build_embed(), view=view)

    @commands.command(name="hangman", aliases=["hm"], help="Play interactive Hangman! E.g. $hangman [prize]")
    async def hangman_cmd(self, ctx: commands.Context, *, prize: Optional[str] = None):
        if prize and not await validate_minigame_prize(ctx, prize):
            return
        word, cat = random.choice(HANGMAN_WORDS)
        view = HangmanView(word, cat, prize=prize, bot=self.bot)
        await ctx.send(embed=view.build_embed(), view=view)

    @commands.command(name="highlow", aliases=["hl", "hilo"], help="Play High-Low Card Streak! E.g. $highlow [bet]")
    async def highlow_cmd(self, ctx: commands.Context, bet: int = 0):
        if bet < 0:
            bet = 0
        if bet > 0:
            eco = await db.get_economy(ctx.guild.id, ctx.author.id)
            if eco["wallet"] < bet:
                return await ctx.send(embed=error_embed("Insufficient Coins", f"You only have `{eco['wallet']:,}` coins."))
            await db.update_economy(ctx.guild.id, ctx.author.id, wallet=eco["wallet"] - bet)
        view = HighLowView(ctx.author, ctx.guild.id, bet, bot=self.bot)
        await ctx.send(embed=view.build_embed(), view=view)

    @commands.command(name="memory", aliases=["pairs", "matchcards"], help="Play interactive 4x4 Emoji Pair Memory match!")
    async def memory_cmd(self, ctx: commands.Context):
        view = MemoryView(ctx.author, bot=self.bot)
        embed = standard_embed(
            title="🧠 Emoji Memory Match (4x4)",
            description=f"👤 **Player:** {ctx.author.mention} • **Pairs:** `0/8` • **Moves:** `0`\n\nFlip two cards to match all pairs!",
            color=0x5865F2,
        )
        await ctx.send(embed=embed, view=view)

    @commands.command(name="duel", aliases=["pvp", "fight", "battle"], help="Challenge a member to turn-based PvP Duel! E.g. $duel @user [bet]")
    async def duel_cmd(self, ctx: commands.Context, opponent: discord.Member, bet: int = 0):
        if opponent.bot or opponent.id == ctx.author.id:
            return await ctx.send(embed=error_embed("Invalid Opponent", "Challenge another human member!"))
        if bet < 0:
            bet = 0
        if bet > 0:
            eco1 = await db.get_economy(ctx.guild.id, ctx.author.id)
            eco2 = await db.get_economy(ctx.guild.id, opponent.id)
            if eco1["wallet"] < bet or eco2["wallet"] < bet:
                return await ctx.send(embed=error_embed("Insufficient Funds", f"Both players need at least `{bet:,}` coins in their wallet."))
            await db.update_economy(ctx.guild.id, ctx.author.id, wallet=eco1["wallet"] - bet)
            await db.update_economy(ctx.guild.id, opponent.id, wallet=eco2["wallet"] - bet)
        view = DuelView(ctx.author, opponent, ctx.guild.id, bet, bot=self.bot)
        await ctx.send(embed=view.build_embed(), view=view)

    @commands.command(name="wouldyourather", aliases=["wyr", "rather"], help="Start an interactive Would You Rather voting game!")
    async def wyr_cmd(self, ctx: commands.Context):
        opt_a, opt_b = random.choice(WYR_QUESTIONS)
        view = WouldYouRatherView(opt_a, opt_b)
        await ctx.send(embed=view.build_embed(), view=view)

    # ==========================================
    # MULTIPLAYER PARTY & CHAT GAMES
    # ==========================================
    @commands.command(
        name="guessparty",
        aliases=["gtnparty", "numberrace"],
        help="Multiplayer multi-round Guess The Number Championship! E.g. $guessparty 3 100 [prize]",
    )
    async def guessparty_cmd(self, ctx: commands.Context, rounds: int = 3, max_num: int = 100, *, prize: Optional[str] = None):
        if ctx.channel.id in self.active_guess_party:
            return await ctx.send(embed=error_embed("Already Running", "A Guess Party is already active here! Type numbers to play or `$gamestop`."))
        if prize and not await validate_minigame_prize(ctx, prize):
            return
        rounds = max(1, min(rounds, 10))
        max_num = max(20, min(max_num, 5000))
        secret = random.randint(1, max_num)
        self.active_guess_party[ctx.channel.id] = {
            "round": 1,
            "total_rounds": rounds,
            "max_num": max_num,
            "secret": secret,
            "scores": {},
            "starter": ctx.author.id,
            "prize": prize,
            "winner_lock": False,
        }
        prize_line = f"\n🎁 **Prize:** `{prize}`" if prize else ""
        await ctx.send(embed=standard_embed(
            title=f"🔢 Multiplayer Guess Party • Round 1/{rounds}",
            description=(
                f"Everyone in chat race to guess the secret number between **1 and {max_num}**!{prize_line}\n\n"
                f"💡 Bot reacts 🔼 (**Higher**) or 🔽 (**Lower**) to guide everyone live!\n"
                f"👑 Hosted by {ctx.author.mention} • Win rounds to climb the scoreboard!"
            ),
            color=0x57F287,
        ))

    @commands.command(
        name="fasttype",
        aliases=["typerace", "wpm"],
        help="Multiplayer Speed Typing chat race with live WPM! E.g. $fasttype [prize]",
    )
    async def fasttype_cmd(self, ctx: commands.Context, *, prize: Optional[str] = None):
        if ctx.channel.id in self.active_fasttype:
            return await ctx.send(embed=error_embed("Already Running", "A typing race is already running here!"))
        if prize and not await validate_minigame_prize(ctx, prize):
            return
        sentence = random.choice(FASTTYPE_SENTENCES)
        self.active_fasttype[ctx.channel.id] = {
            "sentence": sentence,
            "started_at": time.monotonic(),
            "starter": ctx.author.id,
            "prize": prize,
        }
        prize_line = f"\n🎁 **Prize:** `{prize}`" if prize else ""
        # Insert zero-width space hint display to discourage blind copy-paste while staying readable
        spaced = "\u200b".join(list(sentence))
        await ctx.send(embed=standard_embed(
            title="⌨️ Multiplayer Fast-Type Race!",
            description=(
                f"First person to type this exact phrase in chat wins!{prize_line}\n\n"
                f"```text\n{spaced}\n```"
            ),
            color=0x5865F2,
        ))

    @commands.command(
        name="quizparty",
        aliases=["triviaparty", "kahoot"],
        help="Multi-round multiplayer Trivia Party with live leaderboard! E.g. $quizparty 5 [prize]",
    )
    async def quizparty_cmd(self, ctx: commands.Context, rounds: int = 5, *, prize: Optional[str] = None):
        if prize and not await validate_minigame_prize(ctx, prize):
            return
        pool = list(TRIVIA_QUESTIONS) + list(EXTRA_QUIZ_QUESTIONS)
        rounds = max(2, min(rounds, len(pool)))
        chosen = random.sample(pool, rounds)
        scores: Dict[int, int] = {}

        await ctx.send(embed=info_embed(
            "🎉 Quiz Party Starting!",
            f"**{rounds} Rounds** • Click A/B/C/D buttons fast for speed bonus points! Starting in 3 seconds...",
        ))
        await asyncio.sleep(3)

        for idx, q in enumerate(chosen, start=1):
            view = QuizPartyRoundView(q["answer"], q["options"], time.monotonic())
            embed = standard_embed(
                title=f"🧠 Quiz Party • Question {idx}/{rounds}",
                description=f"**{q['q']}**\n\n⏱️ *12 seconds to lock in your answer!*",
                color=0x5865F2,
            )
            msg = await ctx.send(embed=embed, view=view)
            await asyncio.sleep(12)
            for item in view.children:
                item.disabled = True
            for uid, pts in view.earned_points.items():
                scores[uid] = scores.get(uid, 0) + pts

            sorted_lb = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:5]
            lb_str = "\n".join(f"`#{r}` <@{u}> — **{s} pts**" for r, (u, s) in enumerate(sorted_lb, 1)) or "No answers yet"
            await msg.edit(
                embed=standard_embed(
                    title=f"✅ Round {idx}/{rounds} Answer: {q['options'][q['answer']]}",
                    description=f"**Leaderboard:**\n{lb_str}",
                    color=0x2ECC71,
                ),
                view=view,
            )
            if idx < rounds:
                await asyncio.sleep(3)

        if not scores:
            return await ctx.send(embed=info_embed("Quiz Party Ended", "Nobody answered any questions!"))

        top_uid, top_pts = max(scores.items(), key=lambda x: x[1])
        winner = ctx.guild.get_member(top_uid)
        reward_msg = await process_minigame_win(ctx.guild.id, winner, prize) if (winner and prize) else None
        extra = f"\n💎 {reward_msg}" if reward_msg else ""
        lb_lines = "\n".join(f"`#{i}` <@{u}> — **{s} pts**" for i, (u, s) in enumerate(sorted(scores.items(), key=lambda x: x[1], reverse=True)[:10], 1))
        await ctx.send(embed=success_embed(
            "🏆 QUIZ PARTY CHAMPION!",
            f"👑 Winner: <@{top_uid}> with **{top_pts} pts**!{extra}\n\n**Final Standings:**\n{lb_lines}",
        ))
        await send_bot_log(self.bot, ctx.guild, "games", "Quiz Party Winner", f"<@{top_uid}> won with {top_pts} pts!", actor=winner)

    @commands.command(
        name="hotpotato",
        aliases=["potato", "passbomb"],
        help="Multiplayer Hot Potato elimination lobby! Join and pass before it explodes! E.g. $hotpotato [prize]",
    )
    async def hotpotato_cmd(self, ctx: commands.Context, *, prize: Optional[str] = None):
        if prize and not await validate_minigame_prize(ctx, prize):
            return
        lobby = LobbyJoinView("🥔 Hot Potato Party Lobby!", ctx.author, min_players=2, timeout_secs=20)
        msg = await ctx.send(embed=lobby.build_embed(20), view=lobby)
        await asyncio.sleep(20)
        for c in lobby.children:
            c.disabled = True
        try:
            await msg.edit(view=lobby)
        except Exception:
            pass

        alive = list(lobby.players)
        if len(alive) < 2:
            return await ctx.send(embed=error_embed("Not Enough Players", "At least 2 players must click **Join Game** to start Hot Potato!"))

        await ctx.send(embed=info_embed("💣 Potato Lit!", f"**{len(alive)} players** entered! Don't get caught holding the potato when the fuse runs out!"))
        while len(alive) > 1:
            holder = random.choice(alive)
            fuse_end = time.monotonic() + random.uniform(7.0, 14.0)
            while time.monotonic() < fuse_end:
                rem = max(1.5, fuse_end - time.monotonic())
                pview = HotPotatoPassView(holder, alive)
                pmsg = await ctx.send(
                    embed=standard_embed(
                        title="💣🥔 HOT POTATO IS TICKING!",
                        description=f"{holder.mention} has the potato! Click **Pass the Potato!** fast!",
                        color=0xED4245,
                    ),
                    view=pview,
                )
                try:
                    await asyncio.wait_for(pview.passed.wait(), timeout=rem)
                    if pview.next_holder:
                        holder = pview.next_holder
                except asyncio.TimeoutError:
                    for item in pview.children:
                        item.disabled = True
                    try:
                        await pmsg.edit(view=pview)
                    except Exception:
                        pass
                    break
            alive = [p for p in alive if p.id != holder.id]
            await ctx.send(embed=error_embed("💥 BOOM!", f"{holder.mention} got blown up! **{len(alive)}** survivor(s) remaining!"))
            await asyncio.sleep(2)

        winner = alive[0]
        reward_msg = await process_minigame_win(ctx.guild.id, winner, prize) if prize else None
        extra = f"\n💎 {reward_msg}" if reward_msg else ""
        await ctx.send(embed=success_embed("🏆 HOT POTATO SURVIVOR!", f"🎉 {winner.mention} survived the explosions and won!{extra}"))
        await send_bot_log(self.bot, ctx.guild, "games", "Hot Potato Winner", f"{winner.mention} won Hot Potato!", actor=winner)

    @commands.command(
        name="splitsteal",
        aliases=["sos", "prisoner"],
        help="Psychological PvP Split or Steal! Both players choose secretly! E.g. $splitsteal @user [bet]",
    )
    async def splitsteal_cmd(self, ctx: commands.Context, opponent: discord.Member, bet: int = 0):
        if opponent.bot or opponent.id == ctx.author.id:
            return await ctx.send(embed=error_embed("Invalid Opponent", "Challenge another human member!"))
        bet = max(0, bet)
        if bet > 0:
            eco1 = await db.get_economy(ctx.guild.id, ctx.author.id)
            eco2 = await db.get_economy(ctx.guild.id, opponent.id)
            if eco1["wallet"] < bet or eco2["wallet"] < bet:
                return await ctx.send(embed=error_embed("Insufficient Funds", f"Both players need `{bet:,}` coins."))
            await db.update_economy(ctx.guild.id, ctx.author.id, wallet=eco1["wallet"] - bet)
            await db.update_economy(ctx.guild.id, opponent.id, wallet=eco2["wallet"] - bet)
        view = SplitStealView(ctx.author, opponent, ctx.guild.id, bet, bot=self.bot)
        await ctx.send(embed=view.build_embed(), view=view)

    @commands.command(
        name="wordchain",
        aliases=["chainword", "shiritori"],
        help="Multiplayer Word Chain survival! Take turns naming unused words starting with the last letter! E.g. $wordchain [prize]",
    )
    async def wordchain_cmd(self, ctx: commands.Context, *, prize: Optional[str] = None):
        if ctx.channel.id in self.active_wordchain:
            return await ctx.send(embed=error_embed("Already Running", "A Word Chain match is already active in this channel!"))
        if prize and not await validate_minigame_prize(ctx, prize):
            return
        lobby = LobbyJoinView("🔤 Multiplayer Word Chain Lobby!", ctx.author, min_players=2, timeout_secs=20)
        msg = await ctx.send(embed=lobby.build_embed(20), view=lobby)
        await asyncio.sleep(20)
        for c in lobby.children:
            c.disabled = True
        try:
            await msg.edit(view=lobby)
        except Exception:
            pass

        players = [{"member": m, "lives": 2} for m in lobby.players]
        if len(players) < 2:
            return await ctx.send(embed=error_embed("Not Enough Players", "At least 2 players must click **Join Game** to start Word Chain!"))

        used_words: Set[str] = set()
        curr_letter = random.choice("ABCDEGHLMNPRSTW")
        state = {
            "active": True,
            "players": players,
            "idx": 0,
            "letter": curr_letter,
            "used": used_words,
            "future": None,
        }
        self.active_wordchain[ctx.channel.id] = state

        await ctx.send(embed=info_embed("🔤 Word Chain Started!", f"**{len(players)} players** • 2 lives each • 12s per turn!"))
        try:
            while state["active"] and len(players) > 1:
                state["idx"] %= len(players)
                current = players[state["idx"]]
                member = current["member"]
                loop = asyncio.get_running_loop()
                state["future"] = loop.create_future()

                await ctx.send(
                    f"🔗 {member.mention} (`{'❤️'*current['lives']}`) — Type a word starting with **`{state['letter']}`** (12s)!"
                )
                try:
                    word = await asyncio.wait_for(state["future"], timeout=12.0)
                    state["used"].add(word)
                    state["letter"] = word[-1]
                    state["idx"] += 1
                except asyncio.TimeoutError:
                    current["lives"] -= 1
                    if current["lives"] <= 0:
                        players.pop(state["idx"])
                        await ctx.send(f"💥 {member.mention} ran out of time and is **ELIMINATED**! ({len(players)} left)")
                    else:
                        await ctx.send(f"⏰ {member.mention} timed out! (`{'❤️'*current['lives']}` left)")
                        state["idx"] += 1
        finally:
            state["active"] = False
            self.active_wordchain.pop(ctx.channel.id, None)

        if len(players) == 1:
            winner = players[0]["member"]
            reward_msg = await process_minigame_win(ctx.guild.id, winner, prize) if prize else None
            extra = f"\n💎 {reward_msg}" if reward_msg else ""
            await ctx.send(embed=success_embed("🏆 WORD CHAIN CHAMPION!", f"👑 {winner.mention} outlasted everyone (`{len(used_words)}` words chained)!{extra}"))
            await send_bot_log(self.bot, ctx.guild, "games", "Word Chain Winner", f"{winner.mention} won ({len(used_words)} words)!", actor=winner)

    @commands.command(name="gamestop", aliases=["stopgame"], help="Stop active Guess Party, Fast-Type, or Word Chain game in this channel.")
    @commands.has_permissions(manage_messages=True)
    async def gamestop_cmd(self, ctx: commands.Context):
        stopped = []
        if ctx.channel.id in self.active_guess_party:
            del self.active_guess_party[ctx.channel.id]
            stopped.append("Guess Party")
        if ctx.channel.id in self.active_fasttype:
            del self.active_fasttype[ctx.channel.id]
            stopped.append("Fast-Type")
        if ctx.channel.id in self.active_wordchain:
            self.active_wordchain[ctx.channel.id]["active"] = False
            stopped.append("Word Chain")
        if stopped:
            await ctx.send(embed=info_embed("Games Stopped", f"Ended active game(s): **{', '.join(stopped)}**."))
        else:
            await ctx.send(embed=info_embed("No Active Games", "No chat-multiplayer games running in this channel."))

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        ch_id = message.channel.id
        content = (message.content or "").strip()

        # 1. Guess Party chat listener
        gp = self.active_guess_party.get(ch_id)
        if gp and not gp.get("winner_lock") and content.isdigit():
            guess = int(content)
            secret = gp["secret"]
            if guess == secret:
                gp["winner_lock"] = True
                uid = message.author.id
                gp["scores"][uid] = gp["scores"].get(uid, 0) + 1
                rnd = gp["round"]
                total = gp["total_rounds"]
                lb = "\n".join(f"`#{i}` <@{u}> — **{s}** win(s)" for i, (u, s) in enumerate(sorted(gp["scores"].items(), key=lambda x: x[1], reverse=True)[:5], 1))
                if rnd >= total:
                    del self.active_guess_party[ch_id]
                    top_uid, top_wins = max(gp["scores"].items(), key=lambda x: x[1])
                    winner = message.guild.get_member(top_uid)
                    reward_msg = await process_minigame_win(message.guild.id, winner, gp["prize"]) if (winner and gp["prize"]) else None
                    extra = f"\n💎 {reward_msg}" if reward_msg else ""
                    await message.channel.send(embed=success_embed(
                        f"🏆 GUESS PARTY CHAMPION • Round {rnd}/{total} Solved (`{secret}`)!",
                        f"🎉 {message.author.mention} guessed **{secret}**!\n\n👑 **Overall Winner:** <@{top_uid}> (`{top_wins}` round wins){extra}\n\n**Standings:**\n{lb}",
                    ))
                    await send_bot_log(self.bot, message.guild, "games", "Guess Party Winner", f"<@{top_uid}> won the {total}-round Guess Party!", actor=winner)
                else:
                    gp["round"] = rnd + 1
                    gp["secret"] = random.randint(1, gp["max_num"])
                    gp["winner_lock"] = False
                    await message.channel.send(embed=success_embed(
                        f"✅ Round {rnd}/{total} Won by {message.author.display_name}! (Answer: {secret})",
                        f"🔢 **Next Round ({gp['round']}/{total}) STARTED!** Guess a new number from **1 to {gp['max_num']}**!\n\n**Scoreboard:**\n{lb}",
                    ))
            elif guess < secret:
                try:
                    await message.add_reaction("🔼")
                except Exception:
                    pass
            else:
                try:
                    await message.add_reaction("🔽")
                except Exception:
                    pass

        # 2. Fast-Type chat listener
        ft = self.active_fasttype.get(ch_id)
        if ft and content.lower() == ft["sentence"].lower():
            del self.active_fasttype[ch_id]
            elapsed = time.monotonic() - ft["started_at"]
            wpm = calc_wpm(ft["sentence"], elapsed)
            reward_msg = await process_minigame_win(message.guild.id, message.author, ft["prize"]) if ft["prize"] else None
            extra = f"\n💎 {reward_msg}" if reward_msg else ""
            await message.channel.send(embed=success_embed(
                "⌨️ FAST-TYPE WINNER!",
                f"👑 {message.author.mention} typed it in **`{elapsed:.2f}s`** (**`{wpm} WPM`**)!{extra}",
            ))
            await send_bot_log(self.bot, message.guild, "games", "Fast-Type Winner", f"{message.author.mention} finished at {wpm} WPM!", actor=message.author)

        # 3. Word Chain chat listener
        wc = self.active_wordchain.get(ch_id)
        if wc and wc.get("active") and wc.get("players"):
            curr = wc["players"][wc["idx"] % len(wc["players"])]["member"]
            if message.author.id == curr.id:
                ok, res = is_valid_wordchain_word(content, wc["letter"], wc["used"])
                if ok:
                    fut = wc.get("future")
                    if fut and not fut.done():
                        fut.set_result(res)
                        try:
                            await message.add_reaction("✅")
                        except Exception:
                            pass
                else:
                    try:
                        await message.add_reaction("❌")
                    except Exception:
                        pass


async def setup(bot: commands.Bot):
    await bot.add_cog(GamesExtra(bot))
