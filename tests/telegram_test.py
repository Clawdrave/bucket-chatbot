#!/usr/bin/env python3
"""Telegram adapter: edits, Bucket's own words, and rate limits. No network.

    python -m tests.telegram_test
"""

import io
import json
import os
import urllib.error

os.environ["BUCKET_EMBED_BACKEND"] = "none"
os.environ["BUCKET_LLM_BACKEND"] = "none"

import telegram_bot  # noqa: E402
from bucket import config  # noqa: E402
from telegram_bot import BucketBot, TelegramClient, TelegramRateLimited  # noqa: E402

BOT_ID = 99
ADMIN_ID = 42


class RecordingClient:
    def __init__(self):
        self.sent = []

    def send(self, chat_id, text, reply_to=None):
        self.sent.append(text)


class StubBucket:
    def __init__(self):
        self.calls = []

    def handle(self, text, **_kwargs):
        self.calls.append(("handle", text))
        return "a reply"

    def learn_only(self, text):
        self.calls.append(("learn_only", text))

    def cmd_wipe(self):
        self.calls.append(("wipe", ""))
        return "wiped"


def message(text, **extra):
    return {
        "message_id": 1,
        "text": text,
        "chat": {"id": 3, "type": "group"},
        "from": {"id": ADMIN_ID},
        **extra,
    }


def deliver(update):
    """Run one update through the adapter. Returns (bucket calls, sent texts)."""
    bucket, client = StubBucket(), RecordingClient()
    BucketBot(bucket, client, {"id": BOT_ID, "username": "bucketbot"}).handle_update(update)
    return bucket.calls, client.sent


def test_edits_are_learned_but_never_acted_on():
    assert deliver({"edited_message": message("fixed the typo")}) == (
        [("learn_only", "fixed the typo")], [],
    )
    original = config.ADMIN_IDS
    config.ADMIN_IDS = frozenset({ADMIN_ID})
    try:
        assert deliver({"edited_message": message("/wipe confirm")}) == ([], [])
        # The same text as a new message still works.
        assert deliver({"message": message("/wipe confirm")}) == ([("wipe", "")], ["wiped"])
    finally:
        config.ADMIN_IDS = original


def test_bucket_is_never_taught_its_own_words():
    from_bot = {"sender_user": {"id": BOT_ID}}
    from_person = {"sender_user": {"id": 8}}
    quote = {"text": "the moon is a sandwich"}

    for source in (
        {"reply_to_message": {"from": {"id": BOT_ID}}},
        {"external_reply": {"origin": from_bot}},
    ):
        calls, _ = deliver({"message": message("lol what", quote=quote, **source)})
        assert calls == [("handle", "lol what")], calls

    calls, _ = deliver({"message": message("the moon is a sandwich", forward_origin=from_bot)})
    assert calls == [], calls

    # Other people's words are still learned.
    calls, _ = deliver({"message": message(
        "lol what", quote=quote, reply_to_message={"from": {"id": 8}})})
    assert calls == [("handle", "lol what the moon is a sandwich")], calls
    calls, _ = deliver({"message": message("the moon is cheese", forward_origin=from_person)})
    assert calls == [("handle", "the moon is cheese")], calls


def rate_limited_client(failures, retry_after):
    """A client whose first `failures` requests get a 429. Returns it and its log."""
    log = {"requests": 0, "slept": []}

    def urlopen(request, timeout=None):
        log["requests"] += 1
        if log["requests"] <= failures:
            body = json.dumps({"ok": False, "parameters": {"retry_after": retry_after}})
            raise urllib.error.HTTPError(
                "https://example.test", 429, "Too Many Requests", {}, io.BytesIO(body.encode()))
        return io.BytesIO(b'{"ok": true, "result": {}}')

    telegram_bot.urllib.request.urlopen = urlopen
    telegram_bot.time.sleep = log["slept"].append
    return TelegramClient("test"), log


def test_rate_limited_replies_are_retried():
    urlopen, sleep = telegram_bot.urllib.request.urlopen, telegram_bot.time.sleep
    try:
        client, log = rate_limited_client(failures=1, retry_after=7)
        client.send(3, "hello")
        assert log == {"requests": 2, "slept": [7.0]}, log

        # Gives up instead of retrying forever, or waiting out a long ban.
        for failures, retry_after, requests in ((99, 7, telegram_bot.SEND_ATTEMPTS), (99, 3600, 1)):
            client, log = rate_limited_client(failures, retry_after)
            try:
                client.send(3, "hello")
            except TelegramRateLimited:
                pass
            else:
                raise AssertionError("a permanent rate limit was reported as sent")
            assert log["requests"] == requests, log
    finally:
        telegram_bot.urllib.request.urlopen = urlopen
        telegram_bot.time.sleep = sleep


if __name__ == "__main__":
    test_edits_are_learned_but_never_acted_on()
    test_bucket_is_never_taught_its_own_words()
    test_rate_limited_replies_are_retried()
    print("telegram: edits, own words and rate limits behave")
