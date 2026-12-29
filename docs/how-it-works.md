[← Back to the README](../README.md)

# How it works

<picture><source media="(prefers-color-scheme: dark)" srcset="images/flow-dark.png"><img src="images/flow-light.png" alt="Messages from Telegram, Discord or the console go to the learner, which fills six tables; the brain picks a strategy; an optional polish step may only delete or reorder words."></picture>

**The brain never invents words.** Every token it emits came from something a
user typed. It picks between several strategies each turn:

| strategy | what it does |
|---|---|
| `mashup` | welds two lines **retrieved for your topic** together at a random seam |
| `tangent` | states a fact, then wanders off the end of it into markov |
| `phrase` | builds a line around chunks your group actually repeats |
| `collision` | two unrelated facts, joined as though one explains the other |
| `pair` | finds a past message like yours and returns the adjacent reply |
| `factoid` | you mentioned something it has a "X is Y" for |
| `markov` | generates a new sentence, seeded from a word you used |
| `echo` | repeats something it heard once, verbatim, regardless of relevance |
| `inventory` | carries, activates, or discards something it was given |
| `obsession` | a line repeated at it enough times becomes a tic it can't drop |

The top four **compose** — they collide two things it knows rather than
returning one retrieved line. That distinction is the whole voice. The 2008
original sounded unhinged because it used *on-topic* material in the *wrong
shape*, with total confidence:

```
you:    tell me about claude
bucket: claude has really improved lately, even tho Dario beats him
        [collision]

```

Two failure modes sit either side of that. **Noise** is material unrelated to
what you said — which is what a mashup of two *random* lines produces. **Parroting**
is handing your own sentence back, which reads as broken rather than insane.

Parroting is checked against **what was actually typed**, not the message after
the bot's name is stripped off it. Comparing against the stripped version means
`put candy in the bucket` loses its last word before the check runs, and the
echo sails through at 50% overlap. If every strategy parrots, it reaches for
anything else — several random lines, then a stock phrase — before it will
repeat you.

**Replies never end on a word that can't end a sentence.** Composition and markov
both like to stop on one, which reads as the message being cut off:

```
i'm going to beat bucket like he beats his
                                       ^^^
```

`trim_dangling()` drops those trailing words — it can only ever *remove* text,
same rule as the polish layer. This took dangling endings from **10% of replies
(46/420) to 0%**. The list is deliberately strict: "that", "it", "you" and "are"
all look like function words but end perfectly good sentences ("claude never told
me that"), so they're left alone. Leaving a slightly odd ending is better than
amputating a valid one. A line that's *mostly* dangling words is rejected instead
of whittled down.

It's also checked against **the last few lines, not just the current one**
(`BUCKET_NO_REPEAT_WINDOW`, default 6, Bucket's own replies included). Checking
only the current message misses the obvious case:

```
Elle:    so true queen
Elle:    i didnt
Bucket: so true queen        <- passed the guard: shares no words with "i didnt"
```

The window is short on purpose. Bringing the group's catchphrases back around is
what the `phrase` and `obsession` strategies are for — only doing it twice inside
one exchange reads as a stuck bot. Measured over 5 runs of `tests/voice_test.py`,
suppression costs nothing (66% composed with it on vs 65% off) and *narrows* the
spread, since blocking the easy repeat forces a wider strategy mix.

`tests/voice_test.py` measures both and prints samples. It separates prompts with no
corpus recall from replies that ignore a real retrieved anchor, so a fresh seed
corpus does not fail merely because it has never heard a new name:

```bash
python -m tests.voice_test
```

### Phrases

Every 2–4 word run is counted, deduplicated per line so one spammed message
can't dominate, and single-word repeats are discarded. A chunk becomes a phrase
once the group has said it more than once — so these are literally your verbal
tics coming back at you:

```
x8  nuclear codes      x6  dario beats       x4  wet puh
x5  to stab            x5  bucket is         x4  the knife
```

Facts are cleaned on the way in too: trailing filler is stripped and emphatic
verbs collapse, so `Jay does have wet puh remember that` stores as
`Jay | has | wet puh` rather than keeping `remember that` in the object.

```bash
python -m tools.rebuild_phrases --apply    # mine phrases from an existing corpus
```

Its own replies go back into the corpus, chained to whatever prompted them.
That feedback loop is why a phrase repeated a few times snowballs into an
obsession — the same dynamic that turned the original into a machine that mostly
said *all work and no play makes jack a dull boy*.

## Memory

Recall is a blend of two things: literal **word overlap**, scored with SQLite's
own FTS5/BM25 index, and **meaning**, via an embedding per utterance and cosine
similarity. `BUCKET_SEMANTIC_WEIGHT` sets the mix, default 0.65 toward meaning.

**The word-based half stems.** It used to be a hand-rolled IDF scan matching raw
tokens, which meant a query could miss the only lines in the corpus that were
about it:

```
'does it rain a lot'    idf: 0 hits           bm25: it rains here constantly
```

Measured over a fixed query set (`python -m tests.lexical_test`), mean precision@3
went **0.67 → 0.89**. Most of that is the stemming, not BM25's ranking. The old
path is still there behind `BUCKET_FTS=0`, because FTS5 is a compile-time SQLite
option and isn't guaranteed to be present.

**Facts are embedded too.** Without that they're findable only by
substring-matching the subject against your message, so unless you type a name
literally, everything Bucket knows stays invisible:

```
'who is violent'        subject-match: miss   semantic: dario is an abuser
'who can be relied on'  subject-match: miss   semantic: claude can be trusted
```

**Recent turns widen recall when a message can't stand alone.** A line that is
short or leans on a pronoun has nothing to match on its own — `why does he do
that` retrieves the word "why". The previous turn or two is folded into the
*semantic* half of the query only (lexical stays literal, so it never matches
words nobody just said), and only when needed:

```
'why does he do that'   without context -> jay has wet puh
                        with context    -> dario beats claude
```

A self-contained message gets no context, so what you actually said stays the
subject of the reply.

That second half is what lets Bucket answer something phrased nothing like how it
learned it. On the bundled test, against a corpus it was taught in plain
statements and then queried with paraphrases sharing **zero** content words:

| query | word matching | with embeddings |
|---|---|---|
| what do you like to eat | miss | top-1 |
| what kind of vehicle do you own | miss | top-1 |
| did you climb anything recently | miss | top-1 |
| are you picking up a musical instrument | miss | top-3 |
| **overall (top-3 recall)** | **0/5** | **4/5** |

```bash
python -m tests.memory_test
```

Needs `pip install numpy` and `ollama pull nomic-embed-text` (274MB). Without
either, it degrades to word matching and nothing else changes. Vectors are stored
in the same SQLite file and backfilled automatically on startup, so turning this
on later retrofits everything Bucket already knows. They are content-recall
vectors only: there is no attribution vector and no identity metadata attached
to them.

`/recall <text>` shows you exactly what comes back and how strongly — the fastest
way to see why it said something.
