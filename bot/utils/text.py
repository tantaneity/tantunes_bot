import re
import unicodedata

from rapidfuzz import fuzz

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


_FEATURED_ARTISTS = re.compile(r"\s*[\(\[]\s*(feat|ft|with)\b[^\)\]]*[\)\]]", re.IGNORECASE)
_ALTERED_VERSION = re.compile(
    r"\b(slowed|sped|speed|reverb|nightcore|daycore|remix|live|cover|instrumental|karaoke|acapella"
    r"|best part|looped|loop|bass ?boosted|8d|tiktok|mashup|flip|bootleg|edit|extended)\b",
    re.IGNORECASE,
)
_MIN_SAME_TRACK_SCORE = 70


def _comparable(text: str) -> str:
    return normalize(_FEATURED_ARTISTS.sub("", unicodedata.normalize("NFKC", text)))


def _altered_markers(comparable_text: str) -> set[str]:
    return set(_ALTERED_VERSION.findall(comparable_text))


def is_same_track(candidate: str, expected: str) -> bool:
    candidate_text, expected_text = _comparable(candidate), _comparable(expected)
    if _altered_markers(candidate_text) != _altered_markers(expected_text):
        return False
    return fuzz.token_sort_ratio(candidate_text, expected_text) >= _MIN_SAME_TRACK_SCORE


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
