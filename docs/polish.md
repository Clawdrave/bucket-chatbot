[← Back to the README](../README.md)

# Polish layer

Optional and off by default: `BUCKET_LLM_BACKEND=none | anthropic | ollama`.

The engine decides what Bucket says. The polish layer only cleans it up: stutters, doubled words and broken
grammar. It's told not to answer you, add facts or make the line make sense. In one test it turned:

```
i am carrying a lot of things right now cheese is the best food in in the world
  -> i carry lots now cheese is best food in world
```

Asked "what is the capital of france" with the raw reply `small glass owl`, it still said `small glass owl`.

If the LLM is off, unreachable, slow, refuses or returns something unusable, the raw reply is sent as is.
Bucket works the same without it.

## Stopping it from adding words

Telling a small model not to add anything isn't enough. llama3.1:8b will often rewrite the line into its own
answer:

```
engine:   i'm teaching you that god is good
polished: i am learning about a being known as god who possesses the
          quality of goodness somehow
```

So it's checked in code. Each polished line is compared with the raw one, and if it has any noun, verb,
adjective or adverb the raw line didn't, it's thrown away and the raw line is sent. Contractions and word
forms (`i am`/`i'm`, `carry`/`carrying`) are normalized first so they don't count, and small words like
"the" and "is" are allowed.

The model can delete and reorder words. It can't add them.

Expect a lot of rejections. llama3.1:8b adds words on about a third of lines, and those go out unpolished.
`/stats` shows the count:

```
polish: ollama (llama3.1:8b), 3/10 rejected as invented (last: said, thing)
```

If most lines get rejected, the model isn't following the instructions and you're better off with
`BUCKET_LLM_BACKEND=none`. `BUCKET_LLM_STRICT=0` turns the check off, but then it's an LLM chatbot, not
Bucket.

```bash
python -m tests.polish_test
```

## Backends

**Ollama** (local, free): have Ollama running. It picks an installed model, or set `BUCKET_LLM_MODEL`.

Use a non-reasoning model like `llama3.1:8b`, `qwen2.5:7b` or `gemma3:4b`. Reasoning models take several
seconds per line and are more likely to answer the user instead. They do work: the backend calls
`/api/chat` with `think: false`, because with `/api/generate` they use up all their tokens thinking and
return nothing.

`BUCKET_LLM_POLISH_RATE=0.5` polishes only half the replies. It's faster, and a mix of raw and polished
lines reads better anyway.

**Claude**: `pip install anthropic` and set `ANTHROPIC_API_KEY`. The default model is `claude-opus-5`. It
keeps the voice much better than small local models, but every reply is a paid API call, and it won't
rewrite abusive lines (you get the raw line instead). If you don't want that, use `none` or `ollama`.
