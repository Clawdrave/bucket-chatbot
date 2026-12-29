[← Back to the README](../README.md)

# Running it safely

## Turning the chaos down

It learns from message content by default, with no topic filter. Levers if you
change your mind, none of which require touching code:

- `BUCKET_LEARN=0` — freeze the database. It still talks, it stops absorbing.
- `/forget <thing>` — surgical removal of one subject.
- `/literal <thing>` — see exactly what it believes before deciding.
- `BUCKET_CHATTINESS=0` — only speaks when addressed.
- `/wipe confirm` — start over.

Worth knowing before you put it in a group with people you don't know: it will
repeat what it's taught, to everyone, indefinitely, and `/literal` is the only
way to audit that. It's your bot on your token, so its output is yours — and
Telegram's terms apply to it the same as to anything else you run there. Keep
backups of `bucket.sqlite3` if a particular era of it is worth keeping; a wipe
is not reversible.

## Keeping the corpus clean

Pastes get learned like anything else and then recited verbatim — Bucket once
replied with 200 words of Stable Diffusion parameters. Lines over
`BUCKET_MAX_LEARN_WORDS` (55) are rejected, as is anything shaped like metadata
(several of `seed`/`steps`/`cfg`/`sampler`/`model` plus numbers). Replies are
capped at `BUCKET_MAX_REPLY_WORDS` (40) regardless.

```bash
python -m tools.clean_corpus --apply       # remove pastes already stored
python -m tools.rebuild_phrases --apply    # rebuild the chain from what's left
```

## Privacy and public release

The runtime memory is content-only. The SQLite schema does not store account
usernames, message authors, channel/chat IDs, inventory givers, or alias maps,
and the bot has no attribution strategy or identity pages. The names of people
typed into a message are still message content; set `BUCKET_BLOCKED_NAMES` and
run `python -m tools.scrub_legacy --apply` if a deployment must suppress particular
names from generation and display.

Adapters may transiently inspect platform IDs to ignore bot messages or enforce
admin-only commands. Conversation keys used for short-term context and pacing
are in memory only; they never reach SQLite or a network API. Embeddings remain
enabled, but they represent message/fact content for semantic recall, not who
provided it.

Before publishing a folder archive, remove `.env`, `bucket.sqlite3*`, and other
runtime artifacts. They are ignored by Git, but ignored files can still be
included in a ZIP. A fresh clone starts with the privacy-first schema and no
private corpus.

## Public release checklist

Before sharing a folder archive, confirm that it contains no `.env`,
`.env.*.bak`, `bucket.sqlite3*`, `__pycache__`, or local settings. `.gitignore`
keeps these out of commits, but Git does not stop them from entering a ZIP.
The committed `.env.example` contains placeholders only; each deployment should
create its own `.env` locally.
