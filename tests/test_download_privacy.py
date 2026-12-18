import asyncio
import subprocess
from pathlib import Path

from bot.models.track import TrackInfo
from bot.services.download.metadata import _FFMPEG_PATH, strip_metadata
from bot.services.download.request import DownloadRequest
from bot.services.download.ytdlp_source import YtDlpDownloadSource
from bot.services.search import SearchProvider

SOURCE_URL = "https://soundcloud.com/artist/track"


class FakeSoundCloud(SearchProvider):
    def __init__(self, results: list[TrackInfo]) -> None:
        self.results = results
        self.queries: list[str] = []

    @property
    def source(self) -> str:
        return "soundcloud"

    async def search(self, query: str, max_results: int) -> list[TrackInfo]:
        self.queries.append(query)
        return self.results


def _sc_track(slug: str, duration: int) -> TrackInfo:
    return TrackInfo(
        video_id=slug,
        url=f"https://soundcloud.com/artist/{slug}",
        source="soundcloud",
        title="Track",
        performer="Artist",
        duration=duration,
        thumbnail="",
    )


def _resolve(results: list[TrackInfo], url: str, expected_duration: int) -> tuple[str, list[str]]:
    soundcloud = FakeSoundCloud(results)
    request = DownloadRequest(url=url, output_dir="/tmp", expected_duration=expected_duration)
    resolved = asyncio.run(YtDlpDownloadSource(soundcloud)._prefer_soundcloud(request))
    return resolved.url, soundcloud.queries


def test_should_download_from_soundcloud_when_full_track_found_for_youtube_search():
    url, queries = _resolve([_sc_track("preview", 30), _sc_track("full", 200)], "ytsearch1:Artist Track", 201)
    assert url == "https://soundcloud.com/artist/full"
    assert queries == ["Artist Track"]


def test_should_keep_youtube_search_when_soundcloud_has_only_previews():
    url, _ = _resolve([_sc_track("preview", 30)], "ytsearch1:Artist Track", 201)
    assert url == "ytsearch1:Artist Track"


def test_should_not_search_soundcloud_when_url_is_already_direct():
    url, queries = _resolve([_sc_track("full", 200)], SOURCE_URL, 201)
    assert (url, queries) == (SOURCE_URL, [])


def _tagged_audio(path: Path, *encoder_args: str) -> Path:
    subprocess.run(
        [
            _FFMPEG_PATH, "-v", "error", "-f", "lavfi", "-i", "sine=duration=2", *encoder_args,
            "-metadata", f"comment={SOURCE_URL}", "-metadata", "title=Track", str(path),
        ],
        check=True,
    )
    assert SOURCE_URL.encode() in path.read_bytes()
    return path


def test_should_leave_no_tags_or_encoder_traces_when_mp3_stripped(tmp_path: Path):
    path = _tagged_audio(tmp_path / "track.mp3")
    strip_metadata(str(path))
    content = path.read_bytes()
    for trace in (SOURCE_URL.encode(), b"ID3", b"Lavf", b"Lavc", b"Xing", b"Info", b"Track"):
        assert trace not in content


def test_should_leave_no_tags_or_encoder_traces_when_m4a_stripped(tmp_path: Path):
    path = _tagged_audio(tmp_path / "track.m4a", "-flags:a", "+bitexact")
    strip_metadata(str(path))
    content = path.read_bytes()
    assert content[8:12] == b"M4A "
    for trace in (SOURCE_URL.encode(), b"Lavf", b"Lavc", b"Track"):
        assert trace not in content
