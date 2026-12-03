import discord
from discord.ext import commands
from typing import List, Tuple, Dict, Any
from utils.embeds import standard_embed, error_embed, info_embed

MODULES: Dict[str, Dict[str, Any]] = {
    "shop": {
        "title": "🛒 Shop & Storefront",
        "description": "Browse catalog, search products, save wishlists, view combo bundles, and run 1-click setup.",
        "emoji": "🛒",
        "color": 0x2ECC71,
        "commands": [
            ("`$shop [category|search]` / `$store` / `/shop`", "Browse paginated store catalog with live stock, search, cart & wishlist buttons."),
            ("`$shopsetup`", "Admin 1-click Setup Wizard modal/menu for shop name, LTC wallet, channels & staff role."),
            ("`$shoppanel`", "Deploy the customizable purchase panel with instant Buy Ticket button."),
            ("`$shopstats`", "View shop revenue, order counts, top sellers & low-stock alerts."),
            ("`$wishlist [add|remove|clear] [id]` / `$wl`", "Save favorite items and get notified when restocked."),
            ("`$bundles` / `$bundle add|remove`", "View or manage discounted product combo bundles."),
            ("`$flashsale [start|stop]` / `$sale`", "Launch timed store-wide flash sales applied automatically at checkout."),
            ("`$mysterybox [open|create|remove]` / `$mbox`", "Create or open loot Mystery Boxes using Store Credit!"),
            ("`$shopfaq [add|remove]` / `$faq`", "Interactive Shop FAQ dropdown for instant buyer answers."),
            ("`$recentorders` / `$proofs`", "Live verified completed sales ticker feed."),
            ("`$tos` / `$terms` / `/tos`", "View shop Terms of Service, warranty, and refund policy."),
            ("`$restock [#ch] [@everyone] <Item> | <Price> | [Details]`", "Broadcast restock alert with 1-click Buy button and wishlist alerts."),
        ],
    },
    "products": {
        "title": "📦 Product Management",
        "description": "Create, edit, search, inspect, and remove shop catalog products.",
        "emoji": "📦",
        "color": 0x2ECC71,
        "commands": [
            ("`$product list [category]` / `/product list`", "List products available in the shop catalog."),
            ("`$product info <Name/ID>` / `/product info`", "View detailed specs, price, and stock for a product."),
            ("`$product search <query>`", "Search catalog products by name, category, or description."),
            ("`$product add <Name> | <Price> | [Cat] | [Desc]`", "Add a new product to shop inventory."),
            ("`$product edit <ID> <field> <value>`", "Edit an existing product's name, price, category, or description."),
            ("`$product remove <ID>` / `$shopremove` / `$shopdel`", "Remove a product from the catalog by ID."),
            ("`$product stock [name]` / `/product stock`", "Check live digital stock counts across products."),
            ("`$shopadd <Name> | <Price> | [Cat] | [Desc]`", "Quick-add a product to the storefront."),
            ("`$shopedit <ID> [field value]`", "Open an interactive product editor modal or edit fields inline."),
            ("`$shoplist`", "Admin overview of all shop items and IDs."),
        ],
    },
    "purchases": {
        "title": "🛍️ Purchases & Shopping Cart",
        "description": "Instant purchases, shopping cart, promo coupons, and cart checkout.",
        "emoji": "🛍️",
        "color": 0x2ECC71,
        "commands": [
            ("`$buy [product]` / `/buy`", "Initiate purchase flow for a product."),
            ("`$cart` / `/cart`", "View items in your cart and active coupon discount."),
            ("`$cart add <item_id> [qty]`", "Add products to your shopping cart."),
            ("`$cart remove <item_id>`", "Remove an item from your cart."),
            ("`$cart checkout`", "Convert your cart into an order & LTC invoice (applies redeemed coupons!)."),
            ("`$cart clear`", "Empty your shopping cart."),
            ("`$redeem <CODE>` / `/redeem`", "Apply a promo coupon code to your next checkout."),
        ],
    },
    "orders": {
        "title": "📋 Orders & Tracking",
        "description": "Order lookup, real-time tracking, receipts, and order lifecycle management.",
        "emoji": "📋",
        "color": 0x2ECC71,
        "commands": [
            ("`$order view <order_id>` / `/order`", "Inspect order status, blockchain payment, and receipt."),
            ("`$order history [@user]` / `/orders`", "View previous purchases and receipts for a customer."),
            ("`$track <order_or_receipt_id>` / `/track`", "Track the live status of an order or receipt ID."),
            ("`$receipt <receipt_id>` / `/receipt`", "View verified receipt details for a transaction."),
            ("`$order claim <order_id>`", "Staff: claim a pending purchase ticket."),
            ("`$order complete <order_id>`", "Staff: mark an order fulfilled and post deal log."),
            ("`$order cancel <order_id>`", "Cancel a pending purchase order."),
            ("`$order refund <order_id>`", "Admin: record an official order refund."),
        ],
    },
    "payments": {
        "title": "💳 Payments & Gateways",
        "description": "Payment gateway management and automated Litecoin blockchain invoicing.",
        "emoji": "💳",
        "color": 0x2ECC71,
        "commands": [
            ("`$payment` / `$wallets` / `/payment`", "Display accepted payment methods and verified wallet addresses."),
            ("`$setpayment <Name> | <Address> | [Note]`", "Add or update an official payment gateway (or modal if omitted)."),
            ("`$delpayment [ID or Name]`", "Delete a payment gateway by ID, Name, or dropdown."),
            ("`$setshopltc <address>`", "Configure shop receiving Litecoin address for automated invoices."),
        ],
    },
    "ltc": {
        "title": "🪙 Litecoin (LTC) Payments & Wallet Tracking",
        "description": "Send direct on-chain LTC payments, manage your wallet, and track blockchain transactions.",
        "emoji": "🪙",
        "color": 0x345C9C,
        "commands": [
            ("`$pay <address|@user> <amount> [ltc] [-y]` / `/pay`", "Send direct on-chain LTC payment or Discord balance transfer."),
            ("`$wallet` / `/wallet`", "Open Kyoka Wallet Dashboard: balances, deposit address, and key status."),
            ("`$wallet setkey <wif>`", "Link encrypted Litecoin private key to pay from Discord."),
            ("`$wallet deposit`", "Display personal Litecoin deposit address and QR code."),
            ("`$wallet withdraw <address> <amount>`", "Withdraw funds to an external LTC address."),
            ("`$wallet removekey`", "Purge private signing key from database."),
            ("`$wallet help`", "View quick Litecoin wallet setup & safety instructions."),
            ("`$ltc link <address>` / `/ltc`", "Link your public Litecoin wallet address."),
            ("`$ltc balance [@user]`", "Check blockchain balance of a linked wallet."),
            ("`$ltc price`", "View live LTC/USD exchange rate."),
            ("`$ltc portfolio`", "Display balance and USD valuation."),
            ("`$ltc transactions`", "Show recent incoming/outgoing LTC transactions."),
            ("`$ltc unlink`", "Unlink your Litecoin wallet from your profile."),
            ("`$ltc address [@user]`", "Show linked LTC address."),
            ("`$ltc check <address>`", "Audit any public LTC address on-chain."),
            ("`$ltc status <txid>`", "Inspect confirmation count & status of an LTC TXID."),
        ],
    },
    "purchase_tickets": {
        "title": "🎫 Purchase Tickets",
        "description": "Private customer purchase channels, coupons in checkout, and ticket controls.",
        "emoji": "🎫",
        "color": 0x5865F2,
        "commands": [
            ("`$shoppanel [#channel]`", "Deploy interactive purchase ticket launcher panel."),
            ("`$ticket close` / `/ticket close`", "Close the current active purchase ticket."),
            ("`$ticket transcript` / `/ticket transcript`", "Generate HTML and text transcript."),
            ("`$ticket add @user`", "Add a member to the ticket."),
            ("`$ticket remove @user`", "Remove a member from the ticket."),
            ("`$ticket claim`", "Claim ticket as assigned staff handler."),
            ("`$shopsupport [details]`", "Get 24/7 customer support panel info."),
        ],
    },
    "feedback": {
        "title": "⭐ Customer Feedback & Reviews",
        "description": "Verified customer feedback system with 5-star ratings and testimonials.",
        "emoji": "⭐",
        "color": 0xFEE75C,
        "commands": [
            ("`$feedback review <order_id>` / `/feedback`", "Submit a 5-star rating and review for a completed order."),
            ("`$feedback stats`", "View shop customer satisfaction metrics."),
            ("`$feedback user [@user]`", "Inspect all reviews written by a customer."),
            ("`$feedback delete <review_id>`", "Staff only: delete a fraudulent review."),
            ("`$setfeedbackchannel #channel`", "Set channel where customer reviews are posted."),
        ],
    },
    "legit": {
        "title": "✨ Legit Counter & Vouch System",
        "description": "Interactive trust panel with 1-click vouch button and CheckT ledger.",
        "emoji": "✨",
        "color": 0x57F287,
        "commands": [
            ("`$legit` / `/legit`", "View current store legitimacy score and total verified vouches."),
            ("`$legit panel [#channel]`", "Deploy the 'Is Shop Trusted?' panel with Legit & CheckT buttons."),
            ("`$legit name <shop_name>`", "Set custom shop display name on the legit trust panel."),
            ("`$legit check`", "Inspect paginated ledger of users who vouched."),
            ("`$legit remove @user`", "Staff only: remove a fraudulent vouch."),
            ("`$legit reset`", "Admin only: reset all legit vouches."),
        ],
    },
    "deal_logs": {
        "title": "🤝 Deal Completed Logs",
        "description": "Automated polished green receipts logged to the official deal channel.",
        "emoji": "🤝",
        "color": 0x2ECC71,
        "commands": [
            ("`$setdeallog #channel`", "Set official channel for green Deal Completed embeds."),
            ("`$track <receipt_id>`", "Verify receipt authenticity and customer lifetime spend."),
            ("`$mercy @buyer @seller <amount> <details>`", "Post an official Middleman deal completion receipt."),
        ],
    },
    "customer": {
        "title": "👤 Customer Management",
        "description": "Customer CRM profiles, lifetime spending, loyalty tiers, and leaderboards.",
        "emoji": "👤",
        "color": 0x2ECC71,
        "commands": [
            ("`$customer profile [@user]` / `/customer`", "View customer CRM profile: spend, orders & loyalty tier."),
            ("`$customer spend [@user]`", "View verified lifetime spending for a customer."),
            ("`$customer orders [@user]`", "View full purchase history for a customer."),
            ("`$customer feedback [@user]`", "View customer reviews written by a user."),
            ("`$customer leaderboard` / `$customerlb`", "View top customer spending leaderboard."),
            ("`$loyalty [@user]` / `$loyalty setup|remove`", "View VIP Loyalty tier progress, auto-discounts & VIP roles."),
            ("`$storecredit [@user]` / `$storecredit add|remove`", "Check or manage USD Store Credit balances for instant checkout."),
            ("`$giftcard [create|redeem|send|list]` / `$gc`", "Create, redeem, or gift USD Store Credit gift cards."),
            ("`$referral [claim @user]` / `$ref`", "Track buyer referrals and credit friends who invited you."),
        ],
    },
    "staff_tools": {
        "title": "🛡️ Staff Order Processing",
        "description": "Staff order dashboard, claiming, fulfillment, and revenue stats.",
        "emoji": "🛡️",
        "color": 0x5865F2,
        "commands": [
            ("`$shopstaff` / `/staff`", "View pending orders awaiting staff fulfillment."),
            ("`$shopstaff claim <order_id>`", "Claim a pending order to handle delivery."),
            ("`$shopstaff complete <order_id>`", "Complete an order and trigger deal logs."),
            ("`$shopstaff deliver <order_id> <content>`", "Deliver digital credentials/accounts directly to buyer."),
            ("`$shopstaff stats`", "View revenue, daily sales, and top selling products."),
        ],
    },
    "admin_tools": {
        "title": "⚙️ Shop Admin & Settings",
        "description": "Store branding, discounts, promo codes, and configuration.",
        "emoji": "⚙️",
        "color": 0xED4245,
        "commands": [
            ("`$shopsetup`", "Interactive Setup Wizard to configure everything in 1 screen."),
            ("`$setshopname <Name>` / `$shopname <Name>`", "Configure shop branding title (default: Kyoka Shop)."),
            ("`$setshopltc <address>`", "Set official shop Litecoin payment address."),
            ("`$setdeallog #channel`", "Set deal-log channel for completed receipts."),
            ("`$setfeedbackchannel #channel`", "Set customer feedback channel."),
            ("`$coupon create <CODE> <percent>` / `/coupon`", "Create promo codes (also `$coupon view <CODE>`, `$coupon list`)."),
            ("`$settos <text>`", "Set shop Terms of Service."),
        ],
    },
    "bot_logs": {
        "title": "📋 Unified Bot Logs",
        "description": "Set ONE channel to automatically log commands, shop orders, moderation, messages, members, tickets, games & errors.",
        "emoji": "📋",
        "color": 0x5865F2,
        "commands": [
            ("`$setbotlogs [#channel]` / `$setbotlog`", "Instantly set your master Bot Logs channel and verify with a test embed."),
            ("`$botlogs` / `/botlogs`", "Open interactive Log Dashboard with Channel Picker & Category Toggles."),
            ("`$botlogs channel #channel`", "Change the destination Bot Log channel."),
            ("`$botlogs toggle <category|all>`", "Toggle `commands`, `shop`, `moderation`, `messages`, `members`, `tickets`, `games`, `errors`, `server`."),
            ("`$botlogs enable [all]` / `$botlogs disable`", "Turn bot logging ON or PAUSE logging cleanly."),
            ("`$botlogs test`", "Send a diagnostic test embed into your configured Bot Log channel."),
            ("`$botlogs reset`", "Clear the log channel and reset category toggles to defaults."),
        ],
    },
    "ai": {
        "title": "🤖 AI Store & Ticket Manager",
        "description": "24/7 AI assistant for tickets, live inventory scanning, and instant answers.",
        "emoji": "🤖",
        "color": 0x5865F2,
        "commands": [
            ("`$ai <question>` / `$ask`", "Ask the AI Store Assistant any question directly."),
            ("`$stock` / `$inventory` / `/stock`", "View real-time stock counts across all products."),
            ("`$airestock <Item> [list/.txt]`", "Feed raw accounts/keys or attach .txt to auto-import stock."),
            ("`$clearstock <Item>`", "Purge stock records for a specific product."),
            ("`$aimanager <on|off>` / `$aitoggle`", "Toggle automated AI offline ticket assistance."),
            ("`$aisettings`", "View current AI Assistant configuration."),
            ("`$aisetprompt <text>`", "Set custom personality or store rules for the AI."),
        ],
    },
    "games_extra": {
        "title": "🕹️ Arcade, Strategy & PvP Games",
        "description": "Interactive button & modal games with Economy wagering and prize support!",
        "emoji": "🕹️",
        "color": 0xE91E63,
        "commands": [
            ("`$connect4 @user [prize]` / `$c4`", "Interactive 7x6 Connect Four board with PvP turns and prize support."),
            ("`$mines [bet] [bombs]` / `$minesweeper`", "20-tile minefield grid: uncover 💎 gems, raise multiplier & Cash Out!"),
            ("`$wordle [prize]` / `$wordguess`", "Classic 5-letter, 6-try Wordle with 🟩🟨⬛ tile feedback."),
            ("`$hangman [prize]` / `$hm`", "Interactive Hangman with gallows art, letter modal & full-word solve."),
            ("`$highlow [bet]` / `$hl`", "Predict Higher/Lower on cards (2–14) to grow your cashout streak!"),
            ("`$memory` / `$pairs`", "4x4 Emoji Pair Memory match game."),
            ("`$duel @user [bet]` / `$pvp`", "Turn-based RPG PvP battle (Attack, Special, Defend, Heal)."),
            ("`$splitsteal @user [bet]` / `$sos`", "Secret-choice PvP Split or Steal psychological showdown!"),
            ("`$guessparty [rounds] [max] [prize]` / `$gtnparty`", "Multi-round multiplayer Guess The Number championship with scoreboard!"),
            ("`$fasttype [prize]` / `$typerace` / `$wpm`", "Multiplayer chat speed-typing race with live WPM calculation!"),
            ("`$quizparty [rounds] [prize]` / `$kahoot`", "Multi-round Kahoot-style A/B/C/D speed trivia leaderboard party!"),
            ("`$hotpotato [prize]` / `$potato`", "Interactive multiplayer Hot Potato pass-the-bomb survival lobby!"),
            ("`$wordchain [prize]` / `$shiritori`", "Multiplayer Word Chain survival (name words starting with last letter)!"),
            ("`$gamestop` / `$stopgame`", "Staff command to stop active chat-multiplayer games in channel."),
            ("`$wouldyourather` / `$wyr`", "Interactive 2-button community Would You Rather poll."),
        ],
    },
    "games": {
        "title": "🎮 GW Event Mini-Games",
        "description": "Giveaway & chat event games with automatic payouts and channel locks.",
        "emoji": "🎮",
        "color": 0x57F287,
        "commands": [
            ("`$gtn <min> <max> [prize]` / `/gtn`", "Start Guess The Number with live ➕/➖ hints."),
            ("`$gtnhint` / `$gtnstatus` / `$gtnstop`", "Drop clue, check current range & guess count, or stop GTN."),
            ("`$blacktea [prize]` / `$blackteastop`", "Word-bomb elimination tournament (3 lives, 10s timer!)."),
            ("`$roulette [prize]`", "Russian Roulette: 6 chambers, last survivor wins!"),
            ("`$tictactoe @user [prize]` / `$ttt`", "Interactive 3x3 Tic-Tac-Toe button duel."),
            ("`$rps [@user] [prize]`", "Rock Paper Scissors against bot or challenger."),
            ("`$blackjack [prize]` / `$bj`", "Casino Blackjack 21 against the Dealer."),
            ("`$scramble [prize]` / `$scramblestop`", "First to unscramble the word wins!"),
            ("`$drop [delay_sec] [prize]` / `/drop`", "Fast-reaction claim button drop."),
            ("`$mathrace [difficulty] [prize]` / `$mathstop`", "First to solve arithmetic problem wins!"),
            ("`$rumble [lobby_time] [prize]`", "Battle Royale elimination tournament."),
            ("`$trivia [prize]`", "4-button Trivia speed race."),
            ("`$rollgw [time] [prize]`", "High-roll 1-100 dice contest."),
            ("`$hack @user` / `$whisper @user <msg>`", "Simulated cyber hack animation & secret button whisper."),
            ("`$gunlock` / `$glock`", "Staff quick channel unlock / lock controls."),
        ],
    },
    "giveaways": {
        "title": "🎁 Ultimate Giveaways Suite",
        "description": "Persistent giveaways with live countdowns, role requirements, and rerolls.",
        "emoji": "🎁",
        "color": 0x5865F2,
        "commands": [
            ("`$gstart <time> [winners] <prize>`", "Start a giveaway (e.g. `$gstart 10m 1w Nitro --role @VIP`)."),
            ("`$gend <message_id>`", "End an active giveaway early and pick winners."),
            ("`$greroll <message_id> [count]`", "Reroll new winner(s) from entrants."),
            ("`$glist`", "List all active giveaways in this server."),
            ("`$gcancel <message_id>`", "Cancel a giveaway without drawing winners."),
        ],
    },
    "economy": {
        "title": "💰 Virtual Economy & Casino",
        "description": "Banking, daily streaks, jobs, crimes, robbing, slots, and casino bets.",
        "emoji": "💰",
        "color": 0xF1C40F,
        "commands": [
            ("`$balance [@user]` / `$bal` / `/balance`", "View wallet, bank balance, and net worth."),
            ("`$daily` / `/daily`", "Claim daily reward streak bonus."),
            ("`$work` / `$beg` / `$crime`", "Earn cash through work, begging, or risky heists."),
            ("`$rob @user`", "Attempt to steal wallet coins from another member."),
            ("`$deposit <amount|all>` / `$withdraw <amount|all>`", "Move coins between wallet and bank vault."),
            ("`$paycoins @user <amount>` / `$give`", "Transfer coins to another member."),
            ("`$slots <bet>` / `/slots`", "Spin the 3-reel slot machine (up to 10x!)."),
            ("`$gamble <bet>` / `$bet`", "Double-or-nothing dice roll against the house."),
            ("`$baltop` / `$rich`", "View top richest server members."),
            ("`$infcash [@user]` / `$addcash` / `$setcash`", "Owner only: grant infinite cash or edit wallet balances."),
        ],
    },
    "moderation": {
        "title": "🛡️ Moderation Commands",
        "description": "Essential moderation commands to secure and organize your server.",
        "emoji": "🛡️",
        "color": 0xED4245,
        "commands": [
            ("`$kick @user [reason]` / `/kick`", "Kick a user from the server."),
            ("`$ban @user [reason]` / `/ban`", "Ban a user from the server."),
            ("`$unban <user_id> [reason]`", "Unban a user by their ID."),
            ("`$mute @user <duration> [reason]` / `/mute`", "Timeout a member (e.g. `10m`, `1h`, `7d`)."),
            ("`$unmute @user`", "Remove timeout from a member."),
            ("`$warn @user [reason]` / `/warn`", "Issue an official logged warning + DM."),
            ("`$warnings @user` / `$clearwarnings @user`", "View or clear warnings for a member."),
            ("`$purge <amount> [@user]` / `/purge`", "Bulk delete 1 to 100 messages."),
            ("`$lock [channel] [reason]` / `$unlock [channel]`", "Lock or unlock channel chat permissions."),
            ("`$slowmode <seconds> [channel]`", "Set channel slowmode interval."),
            ("`$nick @user <nickname>`", "Change a member's nickname."),
            ("`$role <add|remove> @user @role`", "Add or remove a role from a member."),
            ("`$setmodlog #channel`", "Set the dedicated moderation audit log channel."),
        ],
    },
    "automod": {
        "title": "🚨 AutoMod Shield & Protection",
        "description": "Real-time protection filters: anti-invite, anti-spam, anti-mentions, anti-caps.",
        "emoji": "🚨",
        "color": 0xE74C3C,
        "commands": [
            ("`$automod` / `/automod`", "View server AutoMod protection dashboard."),
            ("`$automod invite <on|off>`", "Toggle automatic Discord invite link blocker."),
            ("`$automod spam <on|off>`", "Toggle anti-spam flood protection."),
            ("`$automod mentions <on|off>`", "Toggle mass-mention spam blocker."),
            ("`$automod caps <on|off>`", "Toggle excessive ALL-CAPS filter."),
        ],
    },
    "tickets": {
        "title": "🎟️ Ultra-Modular Ticket System",
        "description": "Interactive support tickets with categories, routing, claims, transcripts & invoices.",
        "emoji": "🎟️",
        "color": 0x5865F2,
        "commands": [
            ("`$ticketpanel [#channel]` / `/ticketpanel`", "Deploy modular ticket launcher with category dropdown."),
            ("`$addcategory <name> | [emoji] | [desc]` / `$delcategory <name>`", "Add, update, or remove custom ticket categories."),
            ("`$categories` / `$resetticketcategories`", "List or reset ticket categories."),
            ("`$setcategorychannel` / `$setcategoryrole`", "Route category to a Discord category & staff role."),
            ("`$setticketcategory` / `$setticketrole` / `$setticketlogs`", "Configure default ticket category, staff role & logs."),
            ("`$createembed [#channel]` / `/createembed`", "Open interactive custom embed builder modal."),
            ("`$invoice <amount> <method> [product]`", "Send payment invoice inside a ticket."),
            ("`$ticket <close|transcript|add|remove>`", "Manage active ticket channel."),
        ],
    },
    "trades": {
        "title": "🤝 Live MM Trades & Mercy",
        "description": "Log and track Middleman transactions with verified receipt cards.",
        "emoji": "🤝",
        "color": 0xFEE75C,
        "commands": [
            ("`$mercy [@buyer @seller amt details]` / `/mercy`", "Open MM Receipt modal or log trade directly."),
            ("`$trade <trade_id>` / `/trade`", "Check status and metadata of a trade."),
            ("`$settradechannel #channel`", "Set dedicated channel for live MM receipts."),
        ],
    },
    "vouches": {
        "title": "🌟 Vouch System & Leaderboard",
        "description": "Track member reputation, review history, leaderboards, and star ratings.",
        "emoji": "🌟",
        "color": 0xFEE75C,
        "commands": [
            ("`$vouch @user [1-5] <comment>` / `/vouch`", "Submit a reputation vouch for a member."),
            ("`$vouches [@user]` / `$rep` / `/vouches`", "View vouches and rating for a user."),
            ("`$vouchleaderboard` / `$vouchlb` / `/vouchlb`", "View top vouched sellers leaderboard."),
            ("`$vouchinfo <id>` / `$delvouch <id>`", "Inspect or remove a vouch record."),
            ("`$vouchstats` / `$importvouches @user <n>`", "Server vouch analytics & legacy import."),
            ("`$setvouchchannel #channel`", "Set channel where vouches are logged."),
        ],
    },
    "welcomer": {
        "title": "👋 Welcomer & Goodbye",
        "description": "Customizable greeting cards, autoroles, and goodbye logs.",
        "emoji": "👋",
        "color": 0x9B59B6,
        "commands": [
            ("`$setwelcome #channel`", "Set channel for welcome cards."),
            ("`$setleave #channel`", "Set channel for member leave logs."),
            ("`$setautorole @role`", "Set automatic role on join."),
            ("`$setwelcomemsg <text>`", "Customize welcome message (`{user.mention}`, `{server}`, `{membercount}`)."),
            ("`$welcometest`", "Simulate and preview your welcome card."),
        ],
    },
    "levels": {
        "title": "📊 Levels & Community XP",
        "description": "Chat XP leveling engine, role rewards, and rank leaderboards.",
        "emoji": "📊",
        "color": 0x5865F2,
        "commands": [
            ("`$rank [@user]` / `$lvl` / `/rank`", "View level, XP bar, and server rank."),
            ("`$leaderboard` / `$top` / `/levels`", "View top XP chatters leaderboard."),
            ("`$levels enable|disable`", "Toggle XP leveling system on or off."),
            ("`$levels channel #channel`", "Set dedicated level-up announcement channel."),
            ("`$levels reward set <lvl> @role` / `remove <lvl>`", "Assign or remove automatic role rewards per level."),
            ("`$setxp @user <xp> [level]` / `$resetlevels`", "Admin: set member XP or reset server levels."),
        ],
    },
    "autoresponder": {
        "title": "📣 Auto-Responder & Triggers",
        "description": "Automated smart replies for FAQs, pricing, and custom triggers.",
        "emoji": "📣",
        "color": 0x2ECC71,
        "commands": [
            ("`$autoresponder` / `$ar`", "Open auto-responder dashboard & variables."),
            ("`$ar add <trigger> | <response>`", "Create an automated reply trigger."),
            ("`$ar remove <trigger>`", "Delete an auto-responder trigger."),
            ("`$ar list`", "List all active triggers in this server."),
        ],
    },
    "fun": {
        "title": "🎉 Fun & Community",
        "description": "Community commands, polls, $say auto-delete, and interactive fun.",
        "emoji": "🎉",
        "color": 0xE91E63,
        "commands": [
            ("`$say <msg>` / `$sayembed <title> | <desc>`", "Make the bot speak cleanly (auto-deletes trigger)."),
            ("`$hi` / `$ping` / `/ping`", "Interactive greeting & real-time WS/API/DB latency telemetry."),
            ("`$8ball <question>` / `$coinflip` / `$roll [max]` / `$roast [@user]`", "Classic quick community toys."),
            ("`$avatar [@user]` / `$userinfo [@user]` / `$serverinfo`", "Profile avatars, user dossiers, and server telemetry."),
            ("`$poll <question>` / `/poll`", "Create a thumbs up/down reaction poll."),
            ("`$spam` / `$cancelspam` / `$setspamusers` / `$removespamuser`", "Authorized-only mention spam & management."),
        ],
    },
    "utility": {
        "title": "🛠️ All-In-One Utility Suite",
        "description": "AFK notices, sticky messages, snipe, calculator, QR codes & assets.",
        "emoji": "🛠️",
        "color": 0x3498DB,
        "commands": [
            ("`$help [query|setup]` / `$h` / `/help`", "Open the interactive Help Desk, Quick Setup Guide, or search any command."),
            ("`$afk [reason]` / `/afk`", "Set AFK status with auto-replies when pinged."),
            ("`$sticky <msg>` / `$unsticky`", "Pin/unpin a persistent sticky bottom message."),
            ("`$snipe` / `$editsnipe` / `/snipe`", "View the last deleted or edited message in channel."),
            ("`$calc <expr>` / `$qrcode <text>`", "Safe math calculator & QR code generator."),
            ("`$roleinfo @role` / `$channelinfo [#ch]`", "Inspect role permissions and channel telemetry."),
            ("`$servericon` / `$serverbanner` / `$userbanner [@user]`", "View full-resolution icons & banners."),
        ],
    },
    "branding": {
        "title": "🎨 Per-Server Bot Branding",
        "description": "Customize the bot's display profile, avatar, banner, bio, and embed accent per server.",
        "emoji": "🎨",
        "color": 0x9B59B6,
        "commands": [
            ("`$botedit` / `$botbrand`", "View current per-server bot branding customization."),
            ("`$botedit name <nick>`", "Set bot nickname / display name in this server."),
            ("`$botedit avatar <url>` / `$botedit banner <url>`", "Set custom per-server avatar or banner."),
            ("`$botedit bio <text>` / `$botedit color <#hex>`", "Set custom branding bio and embed theme color."),
            ("`$botedit view` / `$botedit reset`", "Preview current branding or reset to global defaults."),
        ],
    },
    "premium": {
        "title": "💎 Elite Premium System",
        "description": "Unlock bonus economy rewards, higher limits, and premium perks.",
        "emoji": "💎",
        "color": 0xF1C40F,
        "commands": [
            ("`$premium` / `$perks` / `$vip` / `/premium`", "View server and user premium status & perks."),
            ("`$premium add <id> [duration] [tier]`", "Bot Owner/Staff: grant premium."),
            ("`$premium remove <id>` / `$premium list`", "Bot Owner/Staff: revoke or list active premium."),
        ],
    },
    "owner": {
        "title": "👑 Management, Staff & No-Prefix",
        "description": "Bot control, announcements, DMs, diagnostics, reload & no-prefix access.",
        "emoji": "👑",
        "color": 0x57F287,
        "commands": [
            ("`$announce #channel [Title | ] Message`", "Owner: broadcast an official embed announcement."),
            ("`$dm @user <text>`", "Owner: send a direct message as the bot."),
            ("`$botname <name>` / `/botname`", "Owner: update global bot display name."),
            ("`$setavatar <url>` / `$setbanner <url>`", "Owner: update global bot avatar or banner."),
            ("`$setsupport <url>` / `$support` / `/support`", "Configure or view official support server invite."),
            ("`$botstaff add|remove|list`", "Owner: manage authorized bot staff team."),
            ("`$owner list|add|remove`", "Manage root bot owners."),
            ("`$np add|remove|list|enable|disable|status`", "Manage persistent no-prefix users & toggle."),
            ("`$botstats` / `$checkperms` / `$sync` / `$reload <cog|all>`", "System diagnostics, permissions audit, slash sync & cog hot-reload."),
        ],
    },
    "slash": {
        "title": "⚡ Application Slash Commands (/)",
        "description": "Complete list of native Discord slash `/` commands registered in this bot.",
        "emoji": "⚡",
        "color": 0x5865F2,
        "commands": [
            ("`/help` • `/support` • `/ping` • `/botlogs [#channel]`", "Help menu, support link, diagnostics, and unified bot logs setup."),
            ("`/shop [category]` • `/product` • `/buy` • `/cart`", "Browse storefront, manage products, buy & cart actions."),
            ("`/order` • `/orders` • `/track` • `/receipt` • `/coupon` • `/redeem` • `/staff`", "Orders, live tracking, promo codes, and staff fulfillment."),
            ("`/payment` • `/tos` • `/pay` • `/wallet` • `/ltc` • `/stock`", "Gateways, ToS, LTC on-chain pay/wallet, and stock check."),
            ("`/feedback` • `/legit` • `/customer` • `/vouch` • `/vouchlb` • `/mercy` • `/trade`", "Reviews, legit counter, customer CRM, vouches & MM trades."),
            ("`/ticket <close|transcript>` • `/ticketpanel` • `/createembed`", "Support tickets & custom embed creator modal."),
            ("`/gtn` • `/scramble` • `/drop` • `/balance` • `/daily` • `/slots`", "Minigames and economy casino commands."),
            ("`/afk` • `/snipe` • `/qrcode` • `/calc` • `/avatar` • `/userinfo` • `/serverinfo` • `/poll`", "Server utility & profile tools."),
            ("`/rank` • `/levels` • `/automod` • `/premium` • `/say`", "Leveling, AutoMod shield, Premium & messaging."),
            ("`/warn` • `/mute` • `/kick` • `/ban` • `/purge`", "Moderation enforcement commands."),
            ("`/infcash` • `/addcash` • `/botname` • `/setsupport`", "Bot Owner management commands."),
        ],
    },
}

MODULE_ORDER: List[str] = [
    "shop", "products", "purchases", "orders", "payments", "ltc",
    "purchase_tickets", "feedback", "legit", "deal_logs", "customer",
    "staff_tools", "admin_tools", "bot_logs", "ai",
    "games_extra", "games", "giveaways", "economy", "moderation",
    "automod", "tickets", "trades", "vouches", "welcomer",
    "levels", "autoresponder", "fun", "utility", "branding",
    "premium", "owner", "slash",
]

SHOP_GROUP_KEYS = [
    "shop", "products", "purchases", "orders", "payments", "ltc",
    "purchase_tickets", "feedback", "legit", "deal_logs", "customer",
    "staff_tools", "admin_tools", "bot_logs", "ai",
]

COMMUNITY_GROUP_KEYS = [
    "games_extra", "games", "giveaways", "economy", "moderation",
    "automod", "tickets", "trades", "vouches", "welcomer",
    "levels", "autoresponder", "fun", "utility", "branding",
    "premium", "owner", "slash",
]


def _format_cmd_with_prefix(cmd: str, prefix: str) -> str:
    if prefix == "$":
        return cmd
    return cmd.replace("`$", f"`{prefix}").replace("/ `$", f"/ `{prefix}")


def build_home_embed(bot: commands.Bot, author_name: str, prefix: str) -> discord.Embed:
    latency = round(bot.latency * 1000)
    total_cmds = len(bot.commands) + len(bot.tree.get_commands())
    bot_name = bot.user.name if bot.user else "Kyoka Shop"
    embed = standard_embed(
        title=f"Hey, I'm {bot_name} — Command Center",
        description=(
            "> **All-in-One Storefront, Automated Logging, Games & Community Suite.**\n\n"
            f"• **Gateway Latency:** `{latency}ms`\n"
            f"• **Prefix:** `{prefix}` | **Slash:** `/`\n"
            f"• **Total Active Commands:** `{total_cmds}` across **{len(MODULES)}** modules\n\n"
            "**How to Navigate Easily:**\n"
            "• 🛒 **Dropdown 1:** Shop, Orders, LTC, Staff & **Bot Logs**\n"
            "• 🎮 **Dropdown 2:** Arcade/GW Games, Economy, Moderation & System\n"
            "• 🔍 **Search Command:** Find any command by keyword\n"
            "• ⚡ **Easy Setup Guide:** 60-second setup for Shop & Bot Logs"
        ),
        color=0x2B2D31,
        thumbnail=bot.user.display_avatar.url if bot.user else None,
    )
    embed.set_footer(text=f"Requested by {author_name} • Try {prefix}help <command>")
    return embed


def build_module_embed(module_key: str, author_name: str, prefix: str, page_info: str = "") -> discord.Embed:
    mod = MODULES[module_key]
    desc = f"> {mod['description']}\n\n"
    for cmd, cmd_desc in mod["commands"]:
        formatted = _format_cmd_with_prefix(cmd, prefix)
        desc += f"• **{formatted}**\n  └ *{cmd_desc}*\n"

    if len(desc) > 3950:
        desc = desc[:3920] + "\n*...use search for full syntax.*"

    embed = standard_embed(title=mod["title"], description=desc, color=mod["color"])
    footer = f"Requested by {author_name} • Prefix: {prefix} | Category: {module_key}"
    if page_info:
        footer = f"{page_info} • {footer}"
    embed.set_footer(text=footer)
    return embed


def build_quickstart_embed(author_name: str, prefix: str) -> discord.Embed:
    p = prefix
    embed = standard_embed(
        title="⚡ Kyoka Quick Start & Easy Setup Guide",
        description=(
            "> Get your entire shop, logging, tickets & games running in under 60 seconds!\n\n"
            "**1️⃣ Admin Setup (2 Commands!):**\n"
            f"• `{p}setbotlogs #bot-logs` — Auto-log ALL commands, orders, mod actions, messages & games!\n"
            f"• `{p}shopsetup` — Interactive 1-click wizard for Shop Name, LTC Wallet, Deal Logs & Staff Role!\n\n"
            "**2️⃣ Stock Your Storefront:**\n"
            f"• `{p}shopadd Nitro 1 Month | $5.00 | Subscriptions | Instant delivery`\n"
            f"• `{p}setpayment LTC | ltc1q... | Fast crypto checkout`\n"
            f"• `{p}shoppanel` & `{p}ticketpanel` — Deploy 1-click Buy & Support buttons!\n\n"
            "**3️⃣ Popular Player & Shopper Commands:**\n"
            f"• `{p}shop` • `{p}cart checkout` • `{p}wishlist` • `{p}bundles`\n"
            f"• `{p}connect4 @user` • `{p}mines 200 3` • `{p}wordle` • `{p}duel @user`\n"
            f"• `{p}daily` • `{p}slots 100` • `{p}rank`"
        ),
        color=0x57F287,
    )
    embed.set_footer(text=f"Requested by {author_name} • Click any dropdown above for full module commands")
    return embed


def search_commands_everywhere(bot: commands.Bot, query: str, prefix: str) -> List[Tuple[str, str, str]]:
    clean = query.lower().strip().lstrip("$/")
    results: List[Tuple[str, str, str]] = []
    seen = set()

    for key, mod in MODULES.items():
        for cmd, cmd_desc in mod["commands"]:
            if clean in cmd.lower() or clean in cmd_desc.lower() or clean == key:
                tag = mod["title"].split()[0]
                sig = _format_cmd_with_prefix(cmd, prefix)
                results.append((sig, cmd_desc, tag))
                seen.add(cmd.lower())

    # Dynamic reflection across live registered commands so nothing can ever be hidden!
    for cmd in bot.commands:
        if cmd.hidden:
            continue
        names = [cmd.name] + list(cmd.aliases)
        if any(clean in n.lower() for n in names) or clean in (cmd.help or "").lower():
            sig = f"`{prefix}{cmd.qualified_name} {cmd.signature}`".strip().replace(" `", "`")
            if f"`{prefix}{cmd.qualified_name}".lower() not in "\n".join(seen):
                results.append((f"`{prefix}{cmd.qualified_name}`", cmd.help or "Bot command.", "⚡"))

    for sc in bot.tree.get_commands():
        if clean in sc.name.lower() or clean in (sc.description or "").lower():
            sig = f"`/{sc.name}`"
            if sig not in "\n".join(seen):
                results.append((sig, sc.description or "Slash command.", "⚡"))

    return results


class HelpCategorySelect(discord.ui.Select):
    def __init__(self, bot: commands.Bot, author_name: str, prefix: str, keys: List[str], placeholder: str, row: int, include_home: bool = False):
        self.bot = bot
        self.author_name = author_name
        self.prefix = prefix
        options = []
        if include_home:
            options.append(discord.SelectOption(label="Home Overview", description="Return to main help dashboard", emoji="🏠", value="home"))
        for key in keys[: (24 if include_home else 25)]:
            mod = MODULES[key]
            clean_title = mod["title"]
            # Strip leading emoji for clean SelectOption label
            parts = clean_title.split(" ", 1)
            label = parts[1][:80] if len(parts) > 1 else clean_title[:80]
            options.append(
                discord.SelectOption(
                    label=label,
                    description=mod["description"][:95],
                    emoji=mod.get("emoji", "📘"),
                    value=key,
                )
            )
        super().__init__(placeholder=placeholder, min_values=1, max_values=1, options=options, row=row)

    async def callback(self, interaction: discord.Interaction):
        choice = self.values[0]
        if choice == "home":
            return await interaction.response.edit_message(
                embed=build_home_embed(self.bot, self.author_name, self.prefix),
                view=self.view,
            )
        if isinstance(self.view, HelpView) and choice in MODULE_ORDER:
            self.view.page_idx = MODULE_ORDER.index(choice)
        embed = build_module_embed(choice, self.author_name, self.prefix)
        await interaction.response.edit_message(embed=embed, view=self.view)


# Backward-compatible alias for any module referencing HelpSelect
HelpSelect = HelpCategorySelect


class HelpSearchModal(discord.ui.Modal, title="🔍 Search Any Bot Command"):
    query_input = discord.ui.TextInput(
        label="Command Name or Keyword",
        placeholder="e.g. botlogs, connect4, wishlist, shopedit, kick",
        required=True,
        max_length=50,
    )

    def __init__(self, bot: commands.Bot, author_name: str, prefix: str):
        super().__init__()
        self.bot = bot
        self.author_name = author_name
        self.prefix = prefix

    async def on_submit(self, interaction: discord.Interaction):
        q = self.query_input.value.strip()
        matches = search_commands_everywhere(self.bot, q, self.prefix)
        if not matches:
            return await interaction.response.send_message(
                embed=error_embed("No Matches", f"No commands found matching `{q}`."),
                ephemeral=True,
            )
        desc = f"> Found **{len(matches)}** match(es) for `{q}`:\n\n"
        for sig, cmd_desc, tag in matches[:12]:
            desc += f"• {sig} [{tag}]\n  └ *{cmd_desc}*\n"
        embed = standard_embed(title=f"🔍 Search Results • \"{q}\"", description=desc, color=0x5865F2)
        embed.set_footer(text=f"Requested by {self.author_name}")
        await interaction.response.send_message(embed=embed, ephemeral=True)


class HelpView(discord.ui.View):
    def __init__(self, bot: commands.Bot, author_name: str, prefix: str):
        super().__init__(timeout=300)
        self.bot = bot
        self.author_name = author_name
        self.prefix = prefix
        self.page_idx = -1

        self.add_item(
            HelpCategorySelect(
                bot, author_name, prefix, SHOP_GROUP_KEYS,
                placeholder="🛒 Shop, Orders, LTC, Staff & Bot Logs...",
                row=0, include_home=True,
            )
        )
        self.add_item(
            HelpCategorySelect(
                bot, author_name, prefix, COMMUNITY_GROUP_KEYS,
                placeholder="🎮 Games, Moderation, Utility & System...",
                row=1, include_home=False,
            )
        )

        invite_url = "https://discord.com/oauth2/authorize?client_id=1505515188991033409&permissions=8&scope=bot%20applications.commands"
        if bot.user:
            invite_url = f"https://discord.com/oauth2/authorize?client_id={bot.user.id}&permissions=8&scope=bot%20applications.commands"

        from utils.config_manager import get_support_server
        self.add_item(discord.ui.Button(label="Invite Kyoka Shop", style=discord.ButtonStyle.link, url=invite_url, emoji="🚀", row=3))
        self.add_item(discord.ui.Button(label="Support Server", style=discord.ButtonStyle.link, url=get_support_server(), emoji="💬", row=3))

    @discord.ui.button(label="Search", style=discord.ButtonStyle.primary, emoji="🔍", row=2)
    async def search_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(HelpSearchModal(self.bot, self.author_name, self.prefix))

    @discord.ui.button(label="Easy Setup", style=discord.ButtonStyle.success, emoji="⚡", row=2)
    async def quickstart_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = build_quickstart_embed(self.author_name, self.prefix)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="◀ Prev Module", style=discord.ButtonStyle.secondary, row=2)
    async def prev_mod_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.page_idx <= 0:
            self.page_idx = len(MODULE_ORDER) - 1
        else:
            self.page_idx -= 1
        key = MODULE_ORDER[self.page_idx]
        embed = build_module_embed(key, self.author_name, self.prefix, page_info=f"Module {self.page_idx + 1}/{len(MODULE_ORDER)}")
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Next Module ▶", style=discord.ButtonStyle.secondary, row=2)
    async def next_mod_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page_idx = (self.page_idx + 1) % len(MODULE_ORDER)
        key = MODULE_ORDER[self.page_idx]
        embed = build_module_embed(key, self.author_name, self.prefix, page_info=f"Module {self.page_idx + 1}/{len(MODULE_ORDER)}")
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Home", style=discord.ButtonStyle.secondary, emoji="🏠", row=2)
    async def home_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page_idx = -1
        await interaction.response.edit_message(embed=build_home_embed(self.bot, self.author_name, self.prefix), view=self)


class Help(commands.Cog):
    """Complete interactive help desk with search, quick setup, and paginated module browser."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="help", aliases=["h"], help="Display the complete interactive help desk.")
    async def help_cmd(self, ctx: commands.Context, *, search_query: str = None):
        prefix = ctx.prefix or "$"

        if search_query:
            clean = search_query.lower().strip()
            if clean in ("setup", "quickstart", "start", "guide"):
                return await ctx.send(embed=build_quickstart_embed(ctx.author.display_name, prefix))

            # 1. Exact or partial match on category key
            if clean in MODULES:
                return await ctx.send(embed=build_module_embed(clean, ctx.author.display_name, prefix))
            for key in MODULES:
                if clean in key or key in clean:
                    return await ctx.send(embed=build_module_embed(key, ctx.author.display_name, prefix))

            # 2. Search across MODULES and live bot command registry
            matches = search_commands_everywhere(self.bot, search_query, prefix)
            if matches:
                desc = f"> Found **{len(matches)}** matching commands for `{search_query}`:\n\n"
                for cmd, cmd_desc, tag in matches[:15]:
                    desc += f"• {cmd} [{tag}]\n  └ *{cmd_desc}*\n"
                embed = standard_embed(
                    title=f"🔍 Command Search • \"{search_query}\"",
                    description=desc,
                    color=0x5865F2,
                )
                embed.set_footer(text=f"Requested by {ctx.author.display_name}")
                return await ctx.send(embed=embed)

            return await ctx.send(
                embed=error_embed(
                    "No Matches",
                    f"No command or category found matching `{search_query}`.\nRun `{prefix}help` to browse all categories.",
                )
            )

        embed = build_home_embed(self.bot, ctx.author.display_name, prefix)
        view = HelpView(self.bot, ctx.author.display_name, prefix)
        await ctx.send(embed=embed, view=view)


async def setup(bot: commands.Bot):
    bot.help_command = None
    await bot.add_cog(Help(bot))
