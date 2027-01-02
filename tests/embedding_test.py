#!/usr/bin/env python3
"""Regression tests for embedding identity-aware vector reuse, and for keeping
vectors attached to the right facts when facts are deleted."""

import hashlib
import os
import sqlite3
import tempfile

os.environ["BUCKET_EMBED_BACKEND"] = "none"
os.environ["BUCKET_FTS"] = "0"
os.environ["BUCKET_SEED"] = "0"

from bucket import Bucket, config, core  # noqa: E402
from bucket.db import BucketDB  # noqa: E402
from bucket.embed import pack  # noqa: E402


def new_db() -> BucketDB:
    return BucketDB(os.path.join(tempfile.mkdtemp(), "bucket.sqlite3"))


def test_same_dimension_models_are_not_compatible() -> None:
    db = new_db()
    try:
        uid = db.add_utterance("the same dimension is not the same vector space")
        db.add_factoid("model", "uses", "a vector space")
        fid = db.conn.execute("SELECT id FROM factoids").fetchone()["id"]
        model_a = "ollama:model-a:latest:v1"
        model_b = "ollama:model-b:latest:v1"

        db.add_vector(uid, 3, pack([1.0, 0.0, 0.0]), model_a)
        db.add_fact_vector(fid, 3, pack([0.0, 1.0, 0.0]), model_a)

        assert db.all_vectors(3, model_a) == [(uid, pack([1.0, 0.0, 0.0]))]
        assert db.all_fact_vectors(3, model_a) == [(fid, pack([0.0, 1.0, 0.0]))]
        assert db.count_unvectorized(3, model_a) == 0
        assert len(db.unvectorized_facts(3, model_key=model_a)) == 0

        assert db.has_vector(uid, 3, model_b) is False
        assert len(db.unvectorized(3, model_key=model_b)) == 1
        assert len(db.unvectorized_facts(3, model_key=model_b)) == 1
        assert db.count_unvectorized(3, model_b) == 1
    finally:
        db.close()


def test_legacy_vectors_are_marked_for_rebuild() -> None:
    path = os.path.join(tempfile.mkdtemp(), "legacy.sqlite3")
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE utterances (
            id INTEGER PRIMARY KEY, text TEXT NOT NULL, norm TEXT NOT NULL UNIQUE,
            count INTEGER NOT NULL DEFAULT 1, ts REAL NOT NULL
        );
        CREATE TABLE factoids (
            id INTEGER PRIMARY KEY, subject TEXT NOT NULL, verb TEXT NOT NULL,
            object TEXT NOT NULL, count INTEGER NOT NULL DEFAULT 1, ts REAL NOT NULL,
            UNIQUE (subject, verb, object)
        );
        CREATE TABLE inventory (
            id INTEGER PRIMARY KEY, item TEXT NOT NULL UNIQUE,
            ts REAL NOT NULL, active INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE vectors (
            utterance_id INTEGER PRIMARY KEY, dim INTEGER NOT NULL, vec BLOB NOT NULL
        );
        CREATE TABLE fact_vectors (
            factoid_id INTEGER PRIMARY KEY, dim INTEGER NOT NULL, vec BLOB NOT NULL
        );
        INSERT INTO utterances(id, text, norm, ts)
            VALUES (1, 'legacy vectors have no embedding identity', 'legacy vectors', 0);
        INSERT INTO factoids(id, subject, verb, object, ts)
            VALUES (1, 'legacy', 'needs', 'rebuild', 0);
        INSERT INTO vectors(utterance_id, dim, vec) VALUES (1, 3, x'000000000000000000000000');
        INSERT INTO fact_vectors(factoid_id, dim, vec) VALUES (1, 3, x'000000000000000000000000');
        """
    )
    conn.commit()
    conn.close()

    db = BucketDB(path)
    try:
        current = "ollama:model-current:latest:v1"
        columns = {
            row["name"]
            for row in db.conn.execute("PRAGMA table_info(vectors)")
        }
        fact_columns = {
            row["name"]
            for row in db.conn.execute("PRAGMA table_info(fact_vectors)")
        }
        assert "model_key" in columns
        assert "model_key" in fact_columns
        assert len(db.unvectorized(3, model_key=current)) == 1
        assert len(db.unvectorized_facts(3, model_key=current)) == 1
    finally:
        db.close()


class FakeEmbedder:
    """Deterministic stand-in for Ollama: each text gets its own direction."""

    available = True
    dim = 32
    model = "fake"
    fingerprint = "fake:v1"

    def embed(self, text):
        digest = hashlib.sha256(text.encode()).digest()
        return [byte - 127.5 for byte in digest]

    def embed_batch(self, texts):
        return [self.embed(text) for text in texts]

    def status(self):
        return "fake"


def new_bot() -> Bucket:
    original, core.Embedder = core.Embedder, FakeEmbedder
    try:
        return Bucket(os.path.join(tempfile.mkdtemp(), "bucket.sqlite3"), quiet=True)
    finally:
        core.Embedder = original


def assert_facts_match_their_vectors(bot: Bucket) -> None:
    """Every fact is indexed exactly once, under its own text, and nothing else is."""
    facts = bot.db.conn.execute("SELECT * FROM factoids").fetchall()
    assert len(bot.fact_index) == len(facts), (len(bot.fact_index), len(facts))
    for fact in facts:
        text = f"{fact['subject']} {fact['verb']} {fact['object']}"
        found, score = bot.fact_index.search(bot.embedder.embed(text), 1)[0]
        assert found == fact["id"] and score > 0.999, (text, found, score)


def test_wipe_clears_fact_vectors() -> None:
    bot = new_bot()
    try:
        for i in range(6):
            bot.learn_only(f"gadget{i} is a shiny thing")
        assert_facts_match_their_vectors(bot)

        config.SEED_ENABLED = True  # so the wipe brings back facts with reused ids
        bot.cmd_wipe()
        assert bot.db.stats()["factoids"] > 0
        assert_facts_match_their_vectors(bot)
        bot.learn_only("the ocean is very deep")
        assert_facts_match_their_vectors(bot)
    finally:
        config.SEED_ENABLED = False
        bot.close()


def test_forget_clears_fact_vectors() -> None:
    bot = new_bot()
    try:
        bot.learn_only("the kettle is loud")
        bot.learn_only("the garage is haunted")
        bot.cmd_forget("the garage")
        assert_facts_match_their_vectors(bot)
        bot.learn_only("the ocean is very deep")  # gets the forgotten fact's id
        assert_facts_match_their_vectors(bot)
    finally:
        bot.close()


if __name__ == "__main__":
    test_same_dimension_models_are_not_compatible()
    test_legacy_vectors_are_marked_for_rebuild()
    test_wipe_clears_fact_vectors()
    test_forget_clears_fact_vectors()
    print("embedding tests passed")
