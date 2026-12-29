[← Back to the README](../README.md)

# How it works

<picture><source media="(prefers-color-scheme: dark)" srcset="images/flow-dark.png"><img src="images/flow-light.png" alt="Messages from Telegram, Discord or the console go to the learner, which writes them into six tables. The brain picks a strategy to build a reply. An optional polish step can delete or reorder words."></picture>

Bucket never makes up words. Everything it says came from something someone typed. Each turn it picks one
of these strategies:

| strategy | what it does |
|---|---|
| `mashup` | joins two lines about your topic at a random point |
| `tangent` | says a fact, then keeps going with markov |
| `phrase` | builds a line around phrases the group repeats a lot |
| `collision` | joins two unrelated facts as if one explains the other |
| `pair` | finds a past message like yours and gives the reply that followed it |
| `factoid` | you mentioned something it has an "X is Y" fact about |
| `markov` | generates a sentence starting from one of your words |
| `echo` | repeats something it heard once, relevant or not |
| `inventory` | uses, holds or drops something it was given |
| `obsession` | a line people keep saying to it becomes something it keeps saying |

The first four combine two things it knows. The rest return one thing. The combining ones get more weight,
because that's what made the original funny: it would take something on topic and put it together wrong.

```
you:    tell me about claude
bucket: claude has really improved lately, even tho Dario beats him
        [collision]
```

There are two ways this goes wrong. If the two pieces have nothing to do with what you said, it's just
noise. If it hands your own sentence back to you, it looks broken.

## Filters

Every candidate reply goes through a few checks before it's sent.

**Repeating you.** A reply that overlaps too much with your message is thrown out. The check uses the full
message you typed. An older version stripped the bot's name first, so `put candy in the bucket` lost its
last word, and an echo of it got through at 50% overlap. If every strategy ends up repeating you, it tries a
few random lines and then a stock phrase instead.

**Ending mid-sentence.** Combined lines and markov output often end on a word that can't end a sentence:

```
i'm going to beat bucket like he beats his
```

`trim_dangling()` removes those trailing words. It only ever removes text. This took cut-off replies from
10% (46 of 420) to 0%. Words like "that", "it", "you" and "are" aren't on the list, since they can end a
normal sentence ("claude never told me that"). If most of a line is dangling words, the line is dropped.

**Repeating the chat.** Replies are also checked against the last 6 lines in the chat, Bucket's own
included (`BUCKET_NO_REPEAT_WINDOW`). Checking only the current message missed cases like this:

```
Elle:    so true queen
Elle:    i didnt
Bucket:  so true queen
```

The window is kept short because bringing back the group's catchphrases is the point of `phrase` and
`obsession`. Over 5 runs of the voice test, the filter didn't change how often it combines things (66% with
it, 65% without).

`tests/voice_test.py` prints sample replies and measures all of this:

```bash
python -m tests.voice_test
```

## Phrases

Every run of 2 to 4 words is counted, once per message, so one spammed message doesn't count more. A run
becomes a phrase once it shows up in more than one message:

```
x8  nuclear codes      x6  dario beats       x4  wet puh
x5  to stab            x5  bucket is         x4  the knife
```

Facts get cleaned up when they're stored. Filler at the end is dropped and "does have" becomes "has", so
`Jay does have wet puh remember that` is stored as `Jay | has | wet puh`.

To build phrases from an existing database:

```bash
python -m tools.rebuild_phrases --apply
```

## Search

To find things related to what you said, Bucket combines keyword search (SQLite FTS5) with semantic search
(embeddings). `BUCKET_SEMANTIC_WEIGHT` sets the balance. The default is 0.65 toward semantic.

**Keyword search uses stemming.** The old version matched exact words, so it missed obvious hits:

```
'does it rain a lot'    old: 0 hits           fts5: it rains here constantly
```

On a fixed set of queries, precision@3 went from 0.67 to 0.89 (`python -m tests.lexical_test`). Most of
that comes from stemming. The old search is still there with `BUCKET_FTS=0`, since some SQLite builds
don't include FTS5.

**Facts have their own embeddings.** Without them, a fact was only found if you typed its subject:

```
'who is violent'        subject match: miss   semantic: dario is an abuser
'who can be relied on'  subject match: miss   semantic: claude can be trusted
```

**Short messages use the previous turn or two.** Something like `why does he do that` has almost nothing
to search on. When a message is short or uses a pronoun, the last turn or two are added to the semantic
search (not the keyword search):

```
'why does he do that'   alone        -> jay has wet puh
                        with context -> dario beats claude
```

Semantic search is what lets it answer questions worded differently from what it learned. In the memory
test, it learns some plain statements and is then asked about them with completely different words:

| query | keywords only | with embeddings |
|---|---|---|
| what do you like to eat | miss | top 1 |
| what kind of vehicle do you own | miss | top 1 |
| did you climb anything recently | miss | top 1 |
| are you picking up a musical instrument | miss | top 3 |
| **found in top 3** | **0/5** | **4/5** |

```bash
python -m tests.memory_test
```

This needs `pip install numpy` and `ollama pull nomic-embed-text` (274 MB). Without them it uses keyword
search only. Vectors are stored in the same SQLite file and filled in at startup, so you can turn this on
later and it will cover everything Bucket already knows. They're made from message text only, with nothing
about who said it.

`/recall <text>` shows what search finds for some text, with scores. It's the easiest way to see why Bucket
said something.
