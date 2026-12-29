[← Back to the README](../README.md)

# Setup

Needs Python 3.10+. Install the pinned runtime dependencies with
`python -m pip install -r requirements.txt`. The engine, both chat clients and the Ollama backends are
pure standard library; `numpy` and `discord.py` are only needed for the features
that use them.

```bash
python console.py
```

A local REPL — talk to it, teach it, inspect it, no network involved. The best
way to train it before putting it in front of people.

### Telegram

1. Message [@BotFather](https://t.me/BotFather), send `/newbot`, follow the prompts.
2. Copy `.env.example` to `.env`, paste the token into `BUCKET_TELEGRAM_TOKEN`.
3. **Send BotFather `/setprivacy` → Disable.** Without this Telegram only shows
   the bot messages that name it, so it barely learns anything in groups.
4. Put your numeric Telegram user ID in `BUCKET_ADMIN_IDS`.

```bash
python telegram_bot.py
```

### Discord

```bash
pip install discord.py
```

1. [discord.com/developers/applications](https://discord.com/developers/applications) → New Application.
2. Bot → Reset Token → paste into `BUCKET_DISCORD_TOKEN`.
3. **Bot → Privileged Gateway Intents → enable MESSAGE CONTENT INTENT.** Without
   it Discord delivers empty message bodies and Bucket learns nothing at all.
4. OAuth2 → URL Generator → scope `bot`, permissions *Send Messages* +
   *Read Message History* → open the URL to invite it.
5. Put your Discord user ID in `BUCKET_DISCORD_ADMIN_IDS` (enable Developer Mode,
   right-click yourself → Copy ID). It's a different namespace from Telegram's.

If you enable the Anthropic polish backend, also run
`python -m pip install -r requirements-optional.txt`.

```bash
python discord_bot.py
```

### Both at once, one shared memory

```bash
python run_all.py
```

**Use this rather than running the two scripts side by side.** Two processes
pointed at the same database would each hold their own copy of the vector index
in RAM, so neither could semantically recall anything the other learned until a
restart — they'd agree on stored facts and disagree on what they can remember.
`run_all.py` runs one `Bucket`, one index, both clients: something taught on
Discord is usable on Telegram in the next breath. Access is serialized by a lock,
verified under concurrent load by `tests/shared_memory_test.py`.

### Only one Bucket at a time

Telegram permits exactly one poller per bot token. Start a second Bucket and
Telegram terminates whichever asked last — both instances then spin forever on:

```
[poll error] getUpdates -> HTTP 409: Conflict: terminated by other getUpdates request
```

Startup now takes an OS lock on `<database>.lock`, so a second instance refuses
to start and tells you which PID holds it. The lock is an advisory file lock, not
a PID file, so it releases automatically if the process is killed — there is no
stale lockfile to clean up. If a 409 still appears (something outside this
project polling the same token), the poller says so once and waits rather than
flooding the log.

To find a stray instance:

```powershell
Get-CimInstance Win32_Process -Filter "Name like '%python%'" | Select-Object ProcessId, CommandLine
Stop-Process -Id <pid>
```

### Commands

Telegram uses `/`, Discord uses `!`. Same everywhere otherwise.

| command | who |
|---|---|
| `stats` | anyone — what it knows |
| `who <thing>` | anyone — reverse lookup, e.g. `who is dead` |
| `literal <thing>` | anyone — exactly what it believes about something, unmangled |
| `recall <text>` | anyone — what its memory digs up for that, and how strongly |
| `inventory` | anyone — what it's carrying |
| `say <text>` | anyone — force a reply |
| `forget <thing>` | admin |
| `chattiness <0-1>` | admin — how often it butts in uninvited |
| `wipe confirm` | admin — destroy everything |

On Telegram the command menu is registered automatically at startup, so `/`
autocompletes. Admin commands are published only into the admin's own private
chat — everyone else's menu stays clean and nobody is tempted by `/wipe`. If the
menu looks stale, that's Telegram's client cache; it refreshes on app restart.

### How much it talks

Addressed directly — by name, @mention, reply, or DM — it **always** answers, with
no rate limiting. Uninvited, it follows a rhythm rather than a flat coin flip:

| knob | default | what it does |
|---|---|---|
| `BUCKET_CHATTINESS` | `0.18` | base chance of butting in per message |
| `BUCKET_MIN_GAP` | `25`s | hard quiet period after speaking uninvited |
| `BUCKET_FOLLOWUP_WINDOW` | `150`s | how long the "conversation is live" boost lasts |
| `BUCKET_FOLLOWUP_BOOST` | `2.5` | chance multiplier inside that window |

The gap and the boost matter more than the raw percentage. A flat probability
makes it answer five messages in a row in a busy channel and then vanish for an
hour; the floor stops the flooding and the boost keeps it in a conversation it
already joined. Measured on a simulated busy group (a message every 8s):

```
spoke 79 times out of 400  (19.8% of messages)
shortest gap between replies: 32s (floor is 25s)
addressed directly, 5 times in a row: replied 5/5
```

Rough feel: `0.05` wallflower, `0.18` sociable, `0.35` a lot, `0.6+` exhausting.
`/chattiness 0.3` changes it live and **survives restarts** (stored in the
database, overriding `.env`).

```bash
python -m tests.chatter_test
```

Teach it: `a rock is a small quiet friend`
Hand it things: `alice gives bucket a rock`
It recognizes directional role-play too: `bucket holds the rock` activates it,
and `bucket gives alice the rock` removes it. When Bucket randomly says one of
its established action phrases — `*puts down the rock*`, `*offers you the
rock*`, or `*takes the rock*` — that item is removed from inventory.
