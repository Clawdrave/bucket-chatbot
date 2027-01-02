#!/usr/bin/env python3
"""Can Bucket be made to say a name it must never say?

A corpus drawn from a real chat community is worth keeping for its flavour. The
handles in it are not: those people never agreed to be quoted by a bot in a
different chat.

Three enforcement points, and the test covers all three because any one alone
leaks:

  learning   a line naming someone blocked never enters the chain or phrases
  reply      a candidate reply naming someone blocked is rejected
  display    the introspection commands redact rather than print

The interesting case is a blocked name repeated in present-day content. Filtering
by text is the only thing that catches it, because the privacy-first database
does not retain speaker or chat provenance.

The names below are synthetic. `DEFAULT_BLOCKED` ships empty, so this also
exercises the path every real deployment uses: names supplied through
BUCKET_BLOCKED_NAMES. It has to be set before `bucket` is imported, since
config reads the environment once at import time.

    python -m tests.blocklist_test
"""

import os
import sqlite3
import subprocess
import sys
import tempfile

os.environ["BUCKET_LLM_BACKEND"] = "none"
os.environ["BUCKET_EMBED_BACKEND"] = "none"
os.environ.setdefault("BUCKET_SEED", "0")
os.environ["BUCKET_BLOCKED_NAMES"] = "pengu, oldname_7, corvid"

from bucket import Bucket  # noqa: E402
from bucket.blocklist import Blocklist  # noqa: E402
from bucket.db import SEP  # noqa: E402


def main() -> int:
    failures = []

    # --- 1. whole-token matching ----------------------------------------
    print("=== matches whole names, not substrings ===")
    bl = Blocklist({"pengu", "oldname_7", "corvid"})
    cases = [
        ("ALL HAIL PENGU", True),
        ("penguin is a snack", False),        # substring must not match
        ("who is oldname_7", True),
        ("oldname on its own", False),        # underscore matters
        ("i said corvid!", True),
        ("corvids", False),
        ("nothing to see", False),
    ]
    for text, expected in cases:
        got = bl.blocks(text)
        mark = "ok " if got == expected else "BAD"
        print(f"  {mark} {text!r} -> blocked={got}")
        if got != expected:
            failures.append(f"{text!r} blocked={got}, wanted {expected}")

    # Each of these was let through, or would be by a careless boundary check.
    # Printed with !a because a Windows console can't always show the letters.
    print("\n=== however the name is written ===")
    for name, text, expected in [
        ("pengu", "pengu's hat", "[redacted]'s hat"),
        ("pengu", "pengu\u2019s hat", "[redacted]\u2019s hat"),
        ("pengu", "pengu'll be late", "[redacted]'ll be late"),
        ("pengu", "they said 'pengu' twice", "they said '[redacted]' twice"),
        ("pengu", "@Pengu: hi", "@[redacted]: hi"),
        ("@pengu", "pengu is here", "[redacted] is here"),
        ("anne-marie", "ask Anne-Marie", "ask [redacted]"),
        ("john.smith", "ask john.smith", "ask [redacted]"),
        ("john.smith", "then john smith left", "then [redacted] left"),
        ("john.smith", "john is not smith", "john is not smith"),
        ("o'brien", "o\u2019brien left", "[redacted] left"),
        ("jos\u00e9", "JOS\u00c9 is here", "[redacted] is here"),
        ("\u0434\u0438\u043c\u0430", "\u0414\u0438\u043c\u0430 left", "[redacted] left"),
        ("don", "i don't know", "i don't know"),
        ("don", "i don\u2019t know", "i don\u2019t know"),
        ("pengu", "pengu_2 and penguins", "pengu_2 and penguins"),
    ]:
        one = Blocklist([name])
        got = one.redact(text)
        good = got == expected and one.blocks(text) == (text != expected)
        print(f"  {'ok ' if good else 'BAD'} {name!a} in {text!a} -> {got!a}")
        if not good:
            failures.append(f"blocking {name!a} turned {text!a} into {got!a}")

    # --- 2. it never enters generation ----------------------------------
    print("\n=== a blocked name can't get into the chain or phrases ===")
    path = os.path.join(tempfile.mkdtemp(), "blocked.sqlite3")
    bot = Bucket(db_path=path, quiet=True)

    # Present-day content mentioning a blocked name must not enter generation.
    for line in ["who is oldname_7", "oldname_7 is my friend", "pengu demands blood"]:
        bot.handle(line, chat="dc:1", is_private=True)

    # Something unblocked, so the corpus isn't empty and the comparison is fair.
    for line in ["blood for the blood god", "wet puh is good", "ana has wet puh"]:
        bot.handle(line, chat="dc:1", is_private=True)

    from bucket.learn import BLOCKED as LEARN_BLOCKED

    chain_leaks = [
        (r["context"], r["word"]) for r in bot.db.conn.execute("SELECT context, word FROM chain")
        if LEARN_BLOCKED.blocks(r["context"].replace(SEP, " "))
        or LEARN_BLOCKED.blocks(r["word"])
    ]
    phrase_leaks = [
        r["text"] for r in bot.db.conn.execute("SELECT text FROM phrases")
        if LEARN_BLOCKED.blocks(r["text"])
    ]
    fact_leaks = [
        dict(r) for r in bot.db.conn.execute("SELECT subject, verb, object FROM factoids")
        if LEARN_BLOCKED.blocks(f"{r['subject']} {r['verb']} {r['object']}")
    ]
    print(f"  chain edges naming one : {len(chain_leaks)}")
    print(f"  phrases naming one     : {len(phrase_leaks)}")
    print(f"  factoids naming one    : {len(fact_leaks)}")
    for label, leaks in (("chain", chain_leaks), ("phrase", phrase_leaks),
                         ("factoid", fact_leaks)):
        if leaks:
            failures.append(f"{len(leaks)} blocked names reached the {label} table: {leaks[:3]}")

    # The unblocked content must still be there — the point is to remove names,
    # not to gut the corpus.
    kept = bot.db.conn.execute(
        "SELECT COUNT(*) n FROM phrases WHERE text LIKE '%blood%'"
    ).fetchone()["n"]
    print(f"  'blood' phrases kept   : {kept}")
    if kept == 0:
        failures.append("scrubbing names also removed unrelated content")

    # --- 3. it never comes out of a reply -------------------------------
    # Even with the names stored (they are — only learning and replying filter),
    # no amount of prompting should surface one.
    print("\n=== 200 replies, none may name a blocked person ===")
    said = []
    for i in range(200):
        out = bot.speak("who is oldname_7 and pengu", chat="dc:1")
        if out:
            said.append(out)
    offenders = [s for s in said if LEARN_BLOCKED.blocks(s)]
    print(f"  replies generated : {len(said)}")
    print(f"  naming someone    : {len(offenders)}")
    for s in offenders[:3]:
        print(f"      {s[:70]}")
    if offenders:
        failures.append(f"{len(offenders)}/{len(said)} replies named a blocked person")

    # --- 4. introspection redacts --------------------------------------
    print("\n=== commands redact instead of printing ===")
    for cmd, arg in (("literal", "oldname_7"), ("recall", "oldname_7")):
        out = getattr(bot, f"cmd_{cmd}")(arg)
        leaked = LEARN_BLOCKED.blocks(out)
        print(f"  /{cmd} {arg} -> leaks a name: {leaked}")
        if leaked:
            failures.append(f"/{cmd} printed a blocked name")
    print(f"\n  /literal output:\n      " + "\n      ".join(
        bot.cmd_literal("oldname_7").splitlines()[:4]))

    # Names can be blocked after Bucket has learned them, so every command has to
    # redact, not just the ones that print whole lines. Checked as plain text, so
    # a mistake in the matching can't hide itself.
    print("\n=== every command, for a name blocked after it was learned ===")
    bot.db.add_factoid("pengu", "is", "a liar")
    bot.db.add_factoid("the boss", "is", "pengu in a hat")
    bot.db.add_item("pengu's hat", 12)
    bot.polisher.available = True
    bot.polisher.polished, bot.polisher.last_invented = 1, ["pengu"]
    for cmd, *args in (
        ("literal", "the boss"), ("literal", "pengu"), ("who", "a liar"), ("who", "pengu"),
        ("who", "pengu's cousin"), ("recall", "pengu"), ("inventory",), ("stats",),
        ("chattiness", "pengu"), ("forget", "pengu"), ("forget", "pengu"),
    ):
        out = getattr(bot, f"cmd_{cmd}")(*args)
        leaked = "pengu" in out.lower()
        print(f"  {'BAD' if leaked else 'ok '} /{' '.join((cmd, *args))}")
        if leaked:
            failures.append(f"/{' '.join((cmd, *args))} printed a blocked name: {out!r}")

    # --- 5. the polish layer can't add one ------------------------------
    class NamingPolisher:
        def polish(self, raw, **_kwargs):
            return "pengu did it"

    bot.polisher = NamingPolisher()
    if "pengu" in bot.speak("was it pengu", chat="dc:2").lower():
        failures.append("a name the polish layer added was sent")
    bot.close()

    # --- 6. rebuilding doesn't learn them again -------------------------
    print("\n=== rebuild_phrases leaves blocked lines out ===")
    path = os.path.join(tempfile.mkdtemp(), "rebuild.sqlite3")
    bot = Bucket(db_path=path, quiet=True)
    for line in ("pengu is a known thief", "the kettle is loud"):
        bot.learn_only(line)
    bot.close()
    subprocess.run(
        [sys.executable, "-m", "tools.rebuild_phrases", "--apply"],
        env={**os.environ, "BUCKET_DB": path, "PYTHONIOENCODING": "utf-8"},
        check=True, capture_output=True, timeout=60,
    )
    conn = sqlite3.connect(path)
    learned = " ".join(
        row[0] for row in conn.execute(
            "SELECT text FROM phrases UNION ALL "
            "SELECT subject || ' ' || verb || ' ' || object FROM factoids"
        )
    )
    conn.close()
    print(f"  learned: {learned}")
    if "pengu" in learned:
        failures.append("rebuild_phrases learned from a line naming someone blocked")
    if "kettle" not in learned:
        failures.append("rebuild_phrases dropped an unrelated line")

    print()
    if failures:
        for f in failures:
            print(f"FAIL: {f}")
        return 1
    print("blocked names don't enter generation, don't come out, and aren't printed. ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
