"""Names Bucket must never say.

Any corpus drawn from a real chat community contains handles belonging to people
who never agreed to be quoted by a bot — someone who left and asked to be
scrubbed, a handle that is also a legal name, an old name someone no longer uses.
Their words can stay. Their names shouldn't come back out.

Set `BUCKET_BLOCKED_NAMES` to the handles your corpus needs suppressed. Three
enforcement points, because any one alone leaks:

  learning    a blocked name never enters the chain, phrases or factoids, so
              composition can't emit it in the first place
  reply       any candidate reply containing one is rejected, which catches names
              that got into the corpus before they were blocked, or that arrive
              via live conversation
  display     the introspection commands print corpus text verbatim, so they
               redact — including the subject the user asked about

The reply guard is not redundant with the learning guard. A name already in the
corpus can be repeated by a present-day message, so matching is on the message
*text* itself.

Matching is on whole names and case-insensitive, so "pengu" and "Pengu's" are
blocked but "penguin" is not. Substring matching would silently eat innocent words.
"""

import re

# Ships empty on purpose. A blocklist is data about one specific corpus: the
# handles that matter are the ones in *your* logs, and nobody else's deployment
# is helped by carrying them. Hardcoding them here would also publish the exact
# list of names the feature exists to keep unpublished.
#
# Populate it per-deployment via BUCKET_BLOCKED_NAMES in .env, which is unioned
# in at every use site. Run `python -m tools.scrub_legacy --apply` after adding names to purge
# them from the chain, phrases and factoids retroactively.
#
# Pick whole handles, not common words: matching is per-token, so blocking a
# pronoun or an ordinary noun makes much of the corpus unsayable.
DEFAULT_BLOCKED = frozenset()

_APOSTROPHE = "['\u2019]"  # laptops type the first one, phones the second

# Endings that leave it the same person's name: "dave's", "dave'll". Any other
# letter after an apostrophe makes a different word, so that blocking "don"
# doesn't block "don't".
_ENDING = r"(?:s|d|ll|re|ve)\b"


def _name_pattern(name: str) -> str:
    """A regex for one name, including how it looks once Bucket has split it up.

    Recombined lines are built from text.tokenize() words, which turns
    "john.smith" into "john smith", so any punctuation that splits words has to
    match any other.
    """
    parts = [part for part in re.split(r"[^\w'-]+", name) if part]
    words = [re.escape(part).replace("'", _APOSTROPHE) for part in parts or [name]]
    return r"[^\w'\u2019-]+".join(words)


class Blocklist:
    """A set of names, checked against text as whole words.

    Names can contain anything but spaces and commas, which separate them in
    BUCKET_BLOCKED_NAMES: accents, other alphabets, hyphens, dots. A leading "@"
    is ignored, since that's how people write handles.
    """

    def __init__(self, names=DEFAULT_BLOCKED):
        cleaned = (n.strip().lstrip("@").lower().replace("\u2019", "'") for n in names if n)
        self.names = frozenset(n for n in cleaned if n)
        # Longest first, so "anne-marie" wins over "anne" if both are listed.
        options = "|".join(
            _name_pattern(n) for n in sorted(self.names, key=lambda n: (-len(n), n))
        )
        self._pattern = re.compile(
            rf"(?<!\w)(?<!\w{_APOSTROPHE})(?:{options})"
            rf"(?!\w)(?!{_APOSTROPHE}(?!{_ENDING})\w)",
            re.IGNORECASE,
        )

    def __bool__(self) -> bool:
        # Explicit, so an empty blocklist isn't confused with "not configured".
        return True

    def hits(self, text: str) -> set[str]:
        """Which blocked names appear in this text."""
        if not self.names:
            return set()
        return {
            match.group().lower().replace("\u2019", "'")
            for match in self._pattern.finditer(text or "")
        }

    def blocks(self, text: str) -> bool:
        return bool(self.hits(text))

    def redact(self, text: str) -> str:
        """The same text with every blocked name blanked out."""
        if not self.names:
            return text
        return self._pattern.sub("[redacted]", text)
