<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.png"><img src="docs/images/banner-light.png" alt="Bucket, a hand-drawn grinning bucket. A chatbot that learns from your group chat."></picture>
</p>

<p align="center">
  <a href="https://github.com/Clawdrave/bucket-chatbot/actions/workflows/tests.yml"><img src="https://github.com/Clawdrave/bucket-chatbot/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-257de0" alt="Python 3.10+">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-257de0" alt="MIT license"></a>
</p>

A rebuild of Bucket, the 2008 chatbot that /b/ taught to say garbage.

Like the original, it learns from whatever people say in the chat and talks back using only that. It never
generates a word nobody typed. It just cuts up and recombines what it has heard, usually badly. The rebuild
adds SQLite storage, an n-gram model, optional semantic search, and an optional LLM pass that can fix grammar
but isn't allowed to add words.

It runs on Telegram and Discord at the same time, sharing one memory.

<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/chat-dark.png"><img src="docs/images/chat-light.png" alt="'tell me about claude' gets 'claude has really improved lately, even tho Dario beats him' (collision). 'what do you think about god' gets 'god there is nothing in the bucket' (markov). 'i met dima, hes strange' gets 'all work and no play makes jack a dull boy' (obsession)."></picture>
</p>
<p align="center"><sub>Real replies, tagged with the strategy that produced them. The first is from a live chat, the other two from <code>tests/voice_test.py</code>.</sub></p>

## How it works

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-dark.png"><img src="docs/images/flow-light.png" alt="Messages from Telegram, Discord or the console go to the learner, which writes them into six tables. The brain picks a strategy to build a reply. An optional polish step can delete or reorder words."></picture>

Every message gets split up into a few SQLite tables: the line itself, what it was a reply to, word
transitions, simple "X is Y" facts, recurring phrases, and items people hand the bot. To reply, Bucket tries
its strategies in a random order (weighted, see below) and uses the first reply that passes its filters: no
repeating you back to yourself, no repeating the last few lines, no ending halfway through a sentence.

Its own replies are saved so you can look them up, but it never learns from them. Otherwise it ends up
feeding on itself.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/weights-dark.png"><img src="docs/images/weights-light.png" alt="How often each strategy is tried first: mashup 17%, tangent 14%, phrase 12%, collision 10% (53% combine two things); pair 14%, factoid 10%, markov 10%, obsession 7%, echo 3%, inventory 3% (47% return one thing)."></picture>

About half the time it goes for a strategy that glues two things together, like two lines on the same topic
or two unrelated facts. That's most of what made the original funny. More detail in
[docs/how-it-works.md](docs/how-it-works.md).

## Results

A few fixes, measured before and after. The tests that measured them are in `tests/`.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/results-dark.png"><img src="docs/images/results-light.png" alt="Replies cut off mid-sentence: 10% before, 0% after. Keyword search precision at 3: 0.67 before, 0.89 after. Reworded questions found in the top 3: 0 of 5 before, 4 of 5 after."></picture>

## Quick start

Python 3.10 or newer.

```bash
git clone https://github.com/Clawdrave/bucket-chatbot
cd bucket-chatbot
python -m pip install -r requirements.txt
python console.py
```

`console.py` lets you talk to it locally with no bot account. The core only uses the standard library.
`numpy` is for semantic search and `discord.py` is for Discord.

To run it in a chat, copy `.env.example` to `.env`, add your bot token, then:

```bash
python telegram_bot.py   # Telegram
python discord_bot.py    # Discord
python run_all.py        # both, one shared memory
```

See [docs/setup.md](docs/setup.md) for creating the bots. On Telegram turn privacy mode off, and on
Discord turn on the message content intent, or it won't see messages.

## Docs

- [How it works](docs/how-it-works.md): strategies, phrases, search
- [Setup](docs/setup.md): Telegram, Discord, commands, how often it talks
- [Polish layer](docs/polish.md): the optional LLM pass
- [Running it safely](docs/running-safely.md): limiting what it learns, cleanup, privacy
- [Development](docs/development.md): files, tests, maintenance scripts

`main` is the stable branch. `experimental-development` has unreleased stuff and may break.

## License

[MIT](LICENSE)
