[← Back to the README](../README.md)

# Running it safely

## Limiting what it learns

By default it learns from every message, on any topic. You can change that without touching code:

- `BUCKET_LEARN=0` stops it learning. It still talks.
- `/forget <thing>` deletes what it knows about one thing.
- `/literal <thing>` shows exactly what it has stored about something.
- `BUCKET_CHATTINESS=0` makes it talk only when spoken to.
- `/wipe confirm` deletes everything.

Keep in mind it will repeat what it's taught to anyone in the chat, for as long as it has it, and
`/literal` is the only way to check what it has. You're responsible for what your bot says, and Telegram's
and Discord's rules apply to it. Back up `bucket.sqlite3` if you want to keep it. A wipe can't be undone.

Wiping also erases the old text from the database file itself. It doesn't touch backups, so if you've used
the cleanup tools, delete `bucket.sqlite3.bak` too.

## Keeping junk out

Pasted text gets learned like anything else, and then it comes back word for word. Bucket once replied with
200 words of Stable Diffusion settings. Messages over `BUCKET_MAX_LEARN_WORDS` (55) aren't learned, and
neither is anything that looks like generation settings (several of `seed`, `steps`, `cfg`, `sampler`,
`model` with numbers). Replies are capped at `BUCKET_MAX_REPLY_WORDS` (40).

To clean an existing database:

```bash
python -m tools.clean_corpus --apply       # remove pastes already stored
python -m tools.rebuild_phrases --apply    # rebuild phrases and facts from what's left
```

## Privacy

The database only stores message content. There are no usernames, authors, chat or channel IDs, or records
of who gave it what. Names people type in messages are still part of the message. If you need to stop
certain names from ever being said or shown, list them in `BUCKET_BLOCKED_NAMES` and run
`python -m tools.scrub_legacy --apply` to clean what's already stored. Blocking `dave` also covers `Dave's`
and `@dave`, but not `davenport`. The stored messages keep the name. Commands show it as `[redacted]`.

The chat clients look at platform IDs only to skip bot messages and check admin commands. The short-term
conversation state they keep is in memory only and is never saved or sent anywhere. Embeddings are made
from message text only.

## Sharing your copy

`.env` and `bucket.sqlite3*` are in `.gitignore`, but that doesn't stop them ending up in a ZIP. Before you
share a folder, make sure it has no `.env`, `.env.*.bak`, `bucket.sqlite3*`, `__pycache__` or local
settings. `.env.example` only has placeholders. A fresh clone starts with an empty database.
