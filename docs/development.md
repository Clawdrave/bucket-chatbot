[← Back to the README](../README.md)

# Development

## Files

```
bucket/
  config.py     settings from .env + environment
  db.py         SQLite storage (WAL)
  text.py       tokenizing, normalizing
  learn.py      splits every message into the tables
  brain.py      response strategies + markov generation
  embed.py      semantic memory: embeddings + in-memory vector index
  llm.py        optional polish layer (Claude / Ollama)
  seed.py       small starter corpus so a fresh bot isn't mute
  blocklist.py  names it must never say (BUCKET_BLOCKED_NAMES)
  auth.py       admin check (no admins listed means nobody is admin)
  lock.py       one Bucket per database (cross-process file lock)
  core.py       everything wired together, safe to use from both chat clients at once
console.py       local REPL
telegram_bot.py  Telegram long-polling client (stdlib only)
discord_bot.py   Discord gateway client (discord.py)
run_all.py       both surfaces, one process, one shared memory
tests/           test scripts
tools/           scripts for cleaning up an existing database
```

## Tests

There's no test framework. Each test is a plain script that prints what it checked and exits with an
error if something fails. Run them from the repository root:

```bash
python -m tests.smoke_test          # engine end to end
python -m tests.memory_test         # semantic recall vs word matching
python -m tests.shared_memory_test  # cross-surface memory + concurrency
python -m tests.polish_test         # the LLM never invents content
python -m tests.chatter_test        # talks more without flooding
python -m tests.feedback_test       # it can't talk itself into an obsession
python -m tests.factoid_test        # what sentence shapes become facts
python -m tests.privacy_test        # legacy identity data is migrated and discarded
python -m tests.voice_test          # does it sound like Bucket, or just broken
python -m tests.recall_test         # facts by meaning, pronouns by context
python -m tests.lexical_test        # bm25 vs the idf scan, and index sync
python -m tests.repeat_test         # it won't say back what was just said
python -m tests.blocklist_test      # blocked names: learn, reply, display
python -m tests.inventory_test      # things handed to it, and handed back
python -m tests.access_test         # admin commands fail closed
python -m tests.embedding_test      # vectors stay attached to the right model and facts
python -m tests.storage_test        # deleted text leaves the file, backups are complete
python -m tests.telegram_test       # edits, its own words, rate limits
```

To run all of them (this is what CI does):

```bash
for t in tests/*_test.py; do python -m "tests.$(basename "$t" .py)" || break; done
```

What the main ones check:

- `smoke_test` runs a scripted conversation and checks that every table fills up, facts can be looked up,
  items get picked up, every strategy gets used, an obsession forms, and replies still work with the
  polish layer off.
- `memory_test` checks that semantic search finds reworded questions that keyword search misses.
- `shared_memory_test` checks that something learned on one chat can be found from the other, and runs one
  Bucket from two threads at once to look for race conditions.

`memory_test` and `recall_test` need the embedding model (`ollama pull nomic-embed-text`). Without it
they only show keyword search results, and pass.

## Maintenance tools

Without `--apply` these only show what they would change. With `--apply` they back up the database
first, to `bucket.sqlite3.bak`. Restart Bucket afterwards if it was running.

| command | what it does |
|---|---|
| `python -m tools.clean_corpus --apply` | removes pasted logs and generation settings that were already learned |
| `python -m tools.rebuild_phrases --apply` | rebuilds phrases and facts from everything stored |
| `python -m tools.prune_seed --apply` | removes the starter lines once it has learned from real chats |
| `python -m tools.scrub_legacy --apply` | removes names listed in `BUCKET_BLOCKED_NAMES` from what it can say |
