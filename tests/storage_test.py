#!/usr/bin/env python3
"""Deleted means deleted, and backups are complete.

Reads the database files as raw bytes, because text SQLite has "deleted" can
still be sitting in them.

    python -m tests.storage_test
"""

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

os.environ["BUCKET_EMBED_BACKEND"] = "none"
os.environ["BUCKET_LLM_BACKEND"] = "none"
os.environ["BUCKET_SEED"] = "0"

from bucket import Bucket  # noqa: E402
from bucket.db import BucketDB, backup_database  # noqa: E402

LINES = 200


def new_path() -> Path:
    return Path(tempfile.mkdtemp()) / "bucket.sqlite3"


def occurrences(path: Path, secret: str) -> int:
    """How often `secret` appears in the database, its WAL and its index file."""
    files = [Path(f"{path}{suffix}") for suffix in ("", "-wal", "-shm")]
    return sum(f.read_bytes().lower().count(secret.encode()) for f in files if f.exists())


def test_wipe_erases_the_file() -> None:
    path = new_path()
    bot = Bucket(str(path), quiet=True)
    try:
        for i in range(LINES):
            bot.learn_only(f"wipesecret{i} is a private thing")
        assert occurrences(path, "wipesecret") > 0
        bot.cmd_wipe()
        # While it's still running, not just after a clean shutdown.
        assert occurrences(path, "wipesecret") == 0
    finally:
        bot.close()
    assert occurrences(path, "wipesecret") == 0


def test_old_identity_data_is_erased() -> None:
    path = new_path()
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE utterances (id INTEGER PRIMARY KEY, text TEXT NOT NULL, "
        "norm TEXT NOT NULL UNIQUE, author TEXT, chat TEXT, "
        "count INTEGER NOT NULL DEFAULT 1, ts REAL NOT NULL)"
    )
    conn.executemany(
        "INSERT INTO utterances (text, norm, author, chat, ts) VALUES (?, ?, ?, 'x', 0)",
        [(f"line {i}", f"line {i}", f"authorsecret{i}") for i in range(LINES)],
    )
    conn.commit()
    conn.close()
    assert occurrences(path, "authorsecret") > 0

    db = BucketDB(str(path))
    assert db.stats()["utterances"] == LINES
    db.close()
    assert occurrences(path, "authorsecret") == 0


def test_databases_migrated_by_an_older_release_are_erased() -> None:
    """The columns are already gone, but the old release left the bytes behind."""
    path = new_path()
    BucketDB(str(path)).close()
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA secure_delete=OFF")
    conn.execute("DELETE FROM meta WHERE key = 'file_scrubbed'")
    conn.execute("CREATE TABLE old (author TEXT)")
    conn.executemany("INSERT INTO old VALUES (?)", [(f"authorsecret{i}",) for i in range(LINES)])
    conn.commit()
    conn.execute("DROP TABLE old")
    conn.commit()
    conn.close()
    assert occurrences(path, "authorsecret") > 0

    BucketDB(str(path)).close()
    assert occurrences(path, "authorsecret") == 0


def test_backup_is_complete_while_bucket_is_running() -> None:
    for lines in (3, 40):
        path = new_path()
        bot = Bucket(str(path), quiet=True)
        try:
            for i in range(lines):
                bot.learn_only(f"line number{i} about topic{i}")
            # Move it away from the live files, so it has to stand on its own.
            alone = Path(tempfile.mkdtemp()) / "restored.sqlite3"
            shutil.copy2(backup_database(path), alone)
        finally:
            bot.close()
        conn = sqlite3.connect(alone)
        assert conn.execute("SELECT COUNT(*) FROM utterances").fetchone()[0] == lines
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        conn.close()
        assert not list(path.parent.glob("*.partial.bak"))


def test_every_tool_backs_up_a_running_bucket() -> None:
    for tool in ("clean_corpus", "rebuild_phrases", "prune_seed", "scrub_legacy"):
        path = new_path()
        bot = Bucket(str(path), quiet=True)
        try:
            bot.learn_only("the kettle is loud")
            bot.learn_only("hello")  # a seed line, so prune_seed has work to do
            bot.db.add_utterance("seed 1 steps 20 cfg 7 sampler euler")  # a paste
            total = bot.db.stats()["utterances"]
            result = subprocess.run(
                [sys.executable, "-m", f"tools.{tool}", "--apply"],
                env={**os.environ, "BUCKET_DB": str(path), "PYTHONIOENCODING": "utf-8"},
                capture_output=True, text=True, encoding="utf-8", timeout=60,
            )
            assert result.returncode == 0, f"{tool}: {result.stdout}{result.stderr}"
        finally:
            bot.close()
        conn = sqlite3.connect(f"{path}.bak")
        saved = conn.execute("SELECT COUNT(*) FROM utterances").fetchone()[0]
        conn.close()
        assert saved == total, f"{tool} backed up {saved} of {total} lines"


def test_surfaces_do_not_break_each_other() -> None:
    """Telegram saves its offset and runs commands while Discord is learning."""
    bot = Bucket(str(new_path()), quiet=True)
    done = threading.Event()
    errors = []

    def telegram():
        try:
            while not done.is_set():
                bot.set_meta("telegram_offset", "5")
                bot.cmd_stats()
                bot.cmd_literal("topic1")
                bot.cmd_who("about")
                bot.cmd_inventory()
                bot.cmd_recall("topic1")
        except Exception as exc:  # noqa: BLE001 - the race shows up as all sorts
            errors.append(exc)

    thread = threading.Thread(target=telegram, daemon=True)
    thread.start()
    try:
        for i in range(LINES):
            bot.learn_only(f"line number{i} is about topic{i}")
    finally:
        done.set()
        thread.join()
    assert not errors, errors
    assert bot.db.stats()["utterances"] == LINES
    bot.close()


if __name__ == "__main__":
    test_wipe_erases_the_file()
    test_old_identity_data_is_erased()
    test_databases_migrated_by_an_older_release_are_erased()
    test_backup_is_complete_while_bucket_is_running()
    test_every_tool_backs_up_a_running_bucket()
    test_surfaces_do_not_break_each_other()
    print("deleted text leaves the file, and backups are complete")
