<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.png"><img src="docs/images/banner-light.png" alt="Bucket: a chatbot that learns from your group chat, and only ever says what it was taught. A hand-drawn grinning bucket."></picture>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="docs/how-it-works.md">How it works</a> ·
  <a href="docs/setup.md">Setup</a> ·
  <a href="docs/polish.md">Polish layer</a> ·
  <a href="docs/running-safely.md">Running it safely</a> ·
  <a href="docs/development.md">Development</a>
</p>

<p align="center">
  <a href="https://github.com/Clawdrave/bucket-chatbot/actions/workflows/tests.yml"><img src="https://github.com/Clawdrave/bucket-chatbot/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-257de0" alt="Python 3.10+">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-257de0" alt="MIT license"></a>
</p>

A modern rebuild of Bucket, the 2008 learning chatbot that got famous for being incoherent after /b/ found it
and taught it garbage.

This keeps what made the original interesting — it genuinely learns from the
message content it receives — and rebuilds the machinery so it holds up: SQLite
instead of flat files, a real n-gram model, semantic recall via content-only
embeddings, and an optional LLM layer that smooths delivery without ever
inventing content. Account identity and message attribution are deliberately
outside the memory model.

Runs on Telegram and Discord at the same time, out of one shared memory.

<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/chat-dark.png"><img src="docs/images/chat-light.png" alt="Three exchanges. 'tell me about claude' gets 'claude has really improved lately, even tho Dario beats him' (collision). 'what do you think about god' gets 'god there is nothing in the bucket' (markov). 'i met dima, hes strange' gets 'all work and no play makes jack a dull boy' (obsession)."></picture>
</p>
<p align="center"><sub>Real replies, labelled with the strategy that made them. The first is from a live chat; the other two are from <code>tests/voice_test.py</code> on the starter corpus.</sub></p>

## What makes it Bucket

- **It never invents a word.** Every token it says was typed by a real person. All the design effort goes into
  *choosing* and *recombining* what it already knows.
- **On-topic material, wrong shape, total confidence.** Most of its strategies weld two things it knows together,
  which is what made the original sound unhinged rather than broken.
- **It doesn't parrot, repeat itself or trail off.** Replies that echo you, repeat the last few lines, or end on a
  word that can't end a sentence are thrown out.
- **One memory, two chats.** Something taught on Discord is usable on Telegram in the next breath.
- **Content only.** No usernames, authors or chat IDs are ever stored, and names you list can be blocked from
  ever being said.

## How it works

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-dark.png"><img src="docs/images/flow-light.png" alt="Messages from Telegram, Discord or the console go to the learner, which fills six tables; the brain picks a strategy; an optional polish step may only delete or reorder words."></picture>

Every message is shredded into SQLite tables on the way in. To reply, the brain tries its strategies in a
weighted-random order until one produces something that passes its checks. Its own replies are stored so they can
be recalled, but never learned from, which keeps it from talking itself into a loop.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/weights-dark.png"><img src="docs/images/weights-light.png" alt="Bar chart of how often each strategy is tried first: mashup 17%, tangent 14%, phrase 12%, collision 10% (compose, 53% in all); pair 14%, factoid 10%, markov 10%, obsession 7%, echo 3%, inventory 3% (single source, 47%)."></picture>

The full tour, with every strategy, the phrase miner and how recall works, is in
[How it works](docs/how-it-works.md).

## Measured, not guessed

Past fixes were measured before and after, and the tests that measured them fail if a fix regresses.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/results-dark.png"><img src="docs/images/results-light.png" alt="Three before-and-after results. Replies ending mid-thought: 10% before, 0% after. Keyword recall precision at 3: 0.67 before, 0.89 after. Paraphrase recall in the top 3: 0 of 5 before, 4 of 5 after."></picture>

## Quick start

Needs Python 3.10+.

```bash
git clone https://github.com/Clawdrave/bucket-chatbot
cd bucket-chatbot
python -m pip install -r requirements.txt
python console.py
```

`console.py` is a local REPL: talk to it, teach it, inspect it, no network involved. The engine, the Telegram
client and the Ollama backends are pure standard library; `numpy` (semantic memory) and `discord.py` are only
needed for the features that use them.

To put it in a chat, copy `.env.example` to `.env`, add a bot token, and run one of:

```bash
python telegram_bot.py   # Telegram only
python discord_bot.py    # Discord only
python run_all.py        # both, one shared memory
```

[Setup](docs/setup.md) walks through creating the bots (two settings matter: Telegram privacy mode off, Discord
message content intent on), the commands, and how often it butts in.

## Docs

| page | what's in it |
|---|---|
| [How it works](docs/how-it-works.md) | the strategies, why composing beats retrieving, phrases, and the memory system |
| [Setup](docs/setup.md) | Telegram, Discord, both at once, commands, and tuning how much it talks |
| [Polish layer](docs/polish.md) | the optional LLM pass, and the guard that stops it adding words |
| [Running it safely](docs/running-safely.md) | turning the chaos down, keeping the corpus clean, privacy |
| [Development](docs/development.md) | file layout, the test suite, and maintenance tools |

`main` is the public-release line. `experimental-development` is for unreleased features and is not a supported
release target.

## License

[MIT](LICENSE)
