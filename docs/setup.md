[← Back to the README](../README.md)

# Setup

You need Python 3.10 or newer. Install the dependencies:

```bash
python -m pip install -r requirements.txt
```

The core, the Telegram client and the Ollama backends only use the standard library. `numpy` is for
semantic search and `discord.py` is for Discord.

```bash
python console.py
```

This lets you talk to Bucket locally, with no bot account and no network. It's a good way to teach it some
things before you add it to a chat.

## Telegram

1. Message [@BotFather](https://t.me/BotFather), send `/newbot` and follow the steps.
2. Copy `.env.example` to `.env` and put the token in `BUCKET_TELEGRAM_TOKEN`.
3. Send BotFather `/setprivacy` and choose Disable. If you skip this, the bot only sees messages that
   mention it, so it learns almost nothing in groups.
4. Put your numeric Telegram user ID in `BUCKET_ADMIN_IDS`.

```bash
python telegram_bot.py
```

## Discord

```bash
pip install discord.py
```

1. Go to [discord.com/developers/applications](https://discord.com/developers/applications) and create a
   new application.
2. Under Bot, reset the token and put it in `BUCKET_DISCORD_TOKEN`.
3. Under Bot → Privileged Gateway Intents, turn on Message Content Intent. Without it Discord sends empty
   messages and Bucket can't learn anything.
4. Under OAuth2 → URL Generator, pick the `bot` scope with Send Messages and Read Message History, then open
   the URL to invite it.
5. Put your Discord user ID in `BUCKET_DISCORD_ADMIN_IDS`. To get it, turn on Developer Mode, right-click
   yourself and choose Copy ID. It's not the same as your Telegram ID.

```bash
python discord_bot.py
```

If you use the Anthropic polish backend, also run `python -m pip install -r requirements-optional.txt`.

## Both at once

```bash
python run_all.py
```

Use this instead of running the two scripts separately. Each process keeps its own copy of the search index
in memory, so two separate processes wouldn't find what the other one learned until a restart. `run_all.py`
runs one Bucket for both, so something said on Discord can come up on Telegram right away.
`tests/shared_memory_test.py` checks this, including both sides using it at once.

## One Bucket at a time

Telegram only allows one connection per bot token. If you start a second Bucket, Telegram cuts one off and
both get stuck on:

```
[poll error] getUpdates -> HTTP 409: Conflict: terminated by other getUpdates request
```

To prevent this, Bucket locks `<database>.lock` on startup. A second copy won't start and tells you the PID
of the one that's running. The lock is released by the OS when the process exits, even if it crashes, so
there's no leftover file to delete. If you still get a 409, something else is using the same token. Bucket
logs it once and waits.

To find a stray copy on Windows:

```powershell
Get-CimInstance Win32_Process -Filter "Name like '%python%'" | Select-Object ProcessId, CommandLine
Stop-Process -Id <pid>
```

## Commands

Telegram commands start with `/`, Discord commands with `!`.

| command | who | what it does |
|---|---|---|
| `stats` | anyone | what it knows |
| `who <thing>` | anyone | reverse lookup, e.g. `who is dead` |
| `literal <thing>` | anyone | the facts it has about something, unchanged |
| `recall <text>` | anyone | what search finds for that text, with scores |
| `inventory` | anyone | what it's holding |
| `say <text>` | anyone | make it reply |
| `forget <thing>` | admin | delete what it knows about something |
| `chattiness <0-1>` | admin | how often it talks without being asked |
| `wipe confirm` | admin | delete everything |

On Telegram the command menu is set up automatically at startup. Admin commands only show in the admin's
own private chat. If the menu looks out of date, restart the Telegram app.

## How often it talks

If you talk to it directly (its name, an @mention, a reply or a DM) it always answers. Otherwise it decides
randomly, using these settings:

| setting | default | what it does |
|---|---|---|
| `BUCKET_CHATTINESS` | `0.18` | chance of replying to any message |
| `BUCKET_MIN_GAP` | `25` s | minimum time between unprompted replies |
| `BUCKET_FOLLOWUP_WINDOW` | `150` s | how long it's more likely to reply after it spoke |
| `BUCKET_FOLLOWUP_BOOST` | `2.5` | how much more likely during that time |

With only a flat chance, it would reply to five messages in a row in a busy chat and then go quiet for an
hour. The gap stops the spam, and the boost keeps it in a conversation it's already part of. In a simulated
busy chat (one message every 8 seconds):

```
spoke 79 times out of 400  (19.8% of messages)
shortest gap between replies: 32s (floor is 25s)
addressed directly, 5 times in a row: replied 5/5
```

Roughly: `0.05` is quiet, `0.18` is normal, `0.35` is a lot, `0.6` and up is annoying. `/chattiness 0.3`
changes it right away, and the new value is saved in the database, so it overrides `.env` after a restart.

```bash
python -m tests.chatter_test
```

## Teaching it

Facts: `a rock is a small quiet friend`

Items: `alice gives bucket a rock`. It also understands `bucket holds the rock` (uses it) and
`bucket gives alice the rock` (gives it away). If Bucket says one of its item actions on its own, like
`*puts down the rock*`, `*offers you the rock*` or `*takes the rock*`, the item leaves its inventory.
