[← Back to the README](../README.md)

# Development

## Files

```
bucket/
  config.py     settings from .env + environment
  db.py         SQLite storage (WAL)
  text.py       tokenizing, normalizing
  learn.py      ingestion — shreds every message into the tables
  brain.py      response strategies + markov generation
  embed.py      semantic memory: embeddings + in-memory vector index
  llm.py        optional polish layer (Claude / Ollama)
  seed.py       small starter corpus so a fresh bot isn't mute
  blocklist.py  names that must never be said (BUCKET_BLOCKED_NAMES)
  auth.py       admin allowlist check, fails closed
  lock.py       one Bucket per database (cross-process file lock)
  core.py       everything wired together, thread-safe for multiple surfaces
console.py       local REPL
telegram_bot.py  Telegram long-polling client (stdlib only)
discord_bot.py   Discord gateway client (discord.py)
run_all.py       both surfaces, one process, one shared memory
tests/           standalone test scripts, one per behaviour
tools/           maintenance scripts for an existing database
```

## Tests

There is no test framework: each test is a standalone script that exits non-zero on failure and
prints what it checked. Run them from the repository root as modules:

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
```

All of them, the way CI runs them:

```bash
for t in tests/*_test.py; do python -m "tests.$(basename "$t" .py)" || break; done
```

`smoke_test` feeds it a scripted conversation and asserts every table fills,
factoid recall works, items get picked up, every response strategy fires, an
obsession forms, and the polish layer degrades safely when disabled.
`memory_test` checks paraphrase recall actually beats word matching.
`shared_memory_test` proves a line taught on one surface is recallable from the
other, and hammers one `Bucket` from two threads looking for races.

`memory_test` and `recall_test` need the embedding model (`ollama pull nomic-embed-text`) to show
anything; without it they print the word-matching baseline and pass.

## Maintenance tools

Each one is a dry run by default and backs the database up before it writes with `--apply`.

| command | what it does |
|---|---|
| `python -m tools.clean_corpus --apply` | removes pasted logs and generation-parameter dumps already stored |
| `python -m tools.rebuild_phrases --apply` | re-mines phrases and re-runs fact extraction over the whole corpus |
| `python -m tools.prune_seed --apply` | removes the starter corpus once real conversation exists |
| `python -m tools.scrub_legacy --apply` | purges names in `BUCKET_BLOCKED_NAMES` from everything that feeds generation |
