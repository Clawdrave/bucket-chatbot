[← Back to the README](../README.md)

# The polish layer

Optional, off by default. `BUCKET_LLM_BACKEND=none | anthropic | ollama`.

The engine decides **what** Bucket says. The polish layer only decides how it
comes out — it fixes stutters, doubled words and broken grammar so a line scans
as one spoken sentence, while keeping every idea in it including the nonsense.
It is explicitly instructed not to answer you, add facts, or make anything make
sense. On a live test it turned:

```
i am carrying a lot of things right now cheese is the best food in in the world
  -> i carry lots now cheese is best food in world
```

and when asked "what is the capital of france" with raw output `small glass owl`,
it correctly still said `small glass owl`.

It is optional in every sense — if it's disabled, unreachable, times out, refuses,
or returns junk, the raw engine output is used unchanged. The bot never depends
on it.

### The invention guard

A prompt alone does not hold a small model to "add nothing". Left to itself,
llama3.1:8b will happily turn the engine's line into its own reply:

```
engine:   i'm teaching you that god is good
polished: i am learning about a being known as god who possesses the
          quality of goodness somehow          <- 8 words the engine never said
```

That is Bucket quietly becoming a generic assistant. So the rule is enforced in
code, not in the prompt: every polished line is diffed against the raw one, and
if it contains any noun, verb, adjective or adverb the engine didn't say, it is
discarded and the raw line goes out instead. Contractions and inflections
(`i am`/`i'm`, `carry`/`carrying`) are normalized first so they don't count as
invention, and ordinary grammatical glue is allowed.

The model may delete words and reorder words. It may not add them.

Expect a real rejection rate — llama3.1:8b drifts on roughly a third of lines,
and those replies simply come out unpolished. `/stats` reports the ratio:

```
polish: ollama (llama3.1:8b), 3/10 rejected as invented (last: said, thing)
```

If rejections are most of your traffic, the model is ignoring the brief and
you're better off with `BUCKET_LLM_BACKEND=none`. `BUCKET_LLM_STRICT=0` disables
the guard, which is only sensible if you want an LLM chatbot rather than Bucket.

```bash
python -m tests.polish_test
```

**Ollama** (local, free): just have Ollama running. It auto-detects an installed
model, or set `BUCKET_LLM_MODEL`.

**Prefer a non-reasoning model** — `llama3.1:8b`, `qwen2.5:7b`, `gemma3:4b`. A
reasoning model deliberates for several seconds before rewriting one short
sentence, and is likelier to break character and answer the user. If you do point
it at one, it's handled: the backend uses `/api/chat` with `think: false`, because
`/api/generate` makes reasoning models spend the entire token budget inside a
`<think>` block and return an empty response every single time.

`BUCKET_LLM_POLISH_RATE=0.5` polishes only half the replies — good for latency,
and the mix of raw and smoothed reads better than uniformly smoothed anyway.

**Claude**: `pip install anthropic`, set `ANTHROPIC_API_KEY`. Defaults to
`claude-opus-5`. Faster and much better at keeping the voice, but it's a paid API
call per reply and it will decline to re-voice genuinely abusive content — in
which case you get the raw line instead. If you want zero interference, use
`none` or `ollama`.
