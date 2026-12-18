import re

_PUNCTUATION = re.compile(r"[^\w\s]")
_TITLE_SEPARATOR = " - "


def normalize(text: str) -> str:
    return _PUNCTUATION.sub("", text.lower()).strip()


def parse_artist_title(raw_title: str, fallback_artist: str) -> tuple[str, str]:
    if _TITLE_SEPARATOR in raw_title:
        artist, title = raw_title.split(_TITLE_SEPARATOR, 1)
        return artist.strip(), title.strip()
    return fallback_artist or "Unknown", raw_title


_FILE_EXTENSION = re.compile(r"\.(mp3|wav|flac|m4a|aiff?|ogg)$", re.IGNORECASE)
_BRACKETED_JUNK = re.compile(
    r"\s*[\(\[]\s*(prod\b[^\)\]]*|free\s*(dl|download)[^\)\]]*|official\s*(audio|video|music video)|lyrics?|visualizer)\s*[\)\]]",
    re.IGNORECASE,
)
_TRAILING_PRODUCER = re.compile(r"\s*(//|\||-)?\s*\bprod(\.|uced)?\s*(by\b)?\s+.+$", re.IGNORECASE)
_ARTIST_SEPARATOR = re.compile(r"\s*[-–—]\s+|\s+[-–—]\s*")
_TRAILING_PUNCTUATION = re.compile(r"[\s._\-–—/|]+$")
_EXTRA_SPACES = re.compile(r"\s{2,}")
_UNKNOWN_ARTIST = "Unknown"


def _strip_title_junk(title: str) -> str:
    title = _FILE_EXTENSION.sub("", title.strip())
    title = _BRACKETED_JUNK.sub("", title)
    title = _TRAILING_PRODUCER.sub("", title)
    title = _TRAILING_PUNCTUATION.sub("", title)
    return _EXTRA_SPACES.sub(" ", title).strip()


def clean_soundcloud_track(raw_title: str, uploader: str) -> tuple[str, str]:
    title = _strip_title_junk(raw_title)
    parts = _ARTIST_SEPARATOR.split(title, maxsplit=1)
    if len(parts) == 2 and all(part.strip() for part in parts):
        left, right = (part.strip() for part in parts)
        if normalize(right) == normalize(uploader) and normalize(left) != normalize(uploader):
            return right, left
        return left, right
    return uploader or _UNKNOWN_ARTIST, title or raw_title.strip()
