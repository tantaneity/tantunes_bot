import asyncio
from collections.abc import Callable

import pytest
import yt_dlp

from bot.models.track import TrackInfo
from bot.services.download import DownloadRequest, TrackProtectedError
from bot.services.download.ytdlp_source import YtDlpDownloadSource
from bot.services.search import SearchProvider, YtDlpProvider
from bot.services.soundcloud_extractor import DRM_FLAG, is_drm_protected
from bot.utils.text import is_same_track

PROTECTED_URL = "https://soundcloud.com/the-hellp/here-i-am"
REUPLOAD_URL = "https://soundcloud.com/fan/here-i-am"
EXPECTED = "The Hellp Here I Am"


def _raw_track(*protocols: str) -> dict:
    return {"media": {"transcodings": [{"format": {"protocol": name}} for name in protocols]}}


class FakeSoundCloud(SearchProvider):
    def __init__(self, results: list[TrackInfo]) -> None:
        self._results = results

    @property
    def source(self) -> str:
        return "soundcloud"

    async def search(self, query: str, max_results: int) -> list[TrackInfo]:
        return self._results


def _reupload() -> TrackInfo:
    return TrackInfo("1", REUPLOAD_URL, "soundcloud", "Here I Am", "The Hellp", 226, "")


def _source(
    results: list[TrackInfo], download: Callable[[DownloadRequest], str]
) -> YtDlpDownloadSource:
    source = YtDlpDownloadSource(FakeSoundCloud(results))
    source._download_sync = download
    return source


def _request() -> DownloadRequest:
    return DownloadRequest(
        url=PROTECTED_URL,
        output_dir="/tmp",
        expected_duration=226,
        expected_title="Here I Am",
        expected_artist="The Hellp",
    )


@pytest.mark.parametrize(
    ("protocols", "expected"),
    [
        (("cbc-encrypted-hls", "ctr-encrypted-hls"), True),
        (("ctr-encrypted-hls", "hls"), False),
        ((), False),
    ],
)
def test_should_detect_drm_when_every_stream_is_encrypted(
    protocols: tuple[str, ...], expected: bool
) -> None:
    assert is_drm_protected(_raw_track(*protocols)) is expected


def test_should_hide_protected_tracks_when_searching(monkeypatch: pytest.MonkeyPatch) -> None:
    entries = [
        {"id": "1", "webpage_url": PROTECTED_URL, "title": "Here I Am", DRM_FLAG: True},
        {"id": "2", "webpage_url": REUPLOAD_URL, "title": "Here I Am", DRM_FLAG: False},
    ]
    monkeypatch.setattr(
        yt_dlp.YoutubeDL, "extract_info", lambda self, url, download: {"entries": entries}
    )
    tracks = asyncio.run(YtDlpProvider("soundcloud", "scsearch").search("here i am", 5))
    assert [track.url for track in tracks] == [REUPLOAD_URL]


@pytest.mark.parametrize(
    ("candidate", "expected"),
    [
        ("The Hellp Here I Am", True),
        ("the hellp here i am (feat. Someone)", True),
        ("the hellp here i am (slowed)", False),
        ("The Hellp Here I Am (sped up)", False),
        ("𝙩𝙝𝙚 𝙝𝙚𝙡𝙡𝙥 𝙝𝙚𝙧𝙚 𝙞 𝙖𝙢 [ 𝙩𝙞𝙠𝙩𝙤𝙠 𝙫𝙚𝙧𝙨𝙞𝙤𝙣 ]", False),
        ("JBoogMusic Here I Am", False),
    ],
)
def test_should_accept_only_the_original_when_comparing_names(
    candidate: str, expected: bool
) -> None:
    assert is_same_track(candidate, EXPECTED) is expected


def test_should_accept_altered_version_when_it_was_requested() -> None:
    assert is_same_track("the hellp here i am (slowed)", "The Hellp Here I Am slowed")


def test_should_download_reupload_when_original_is_protected() -> None:
    def download(request: DownloadRequest) -> str:
        if request.url == PROTECTED_URL:
            raise yt_dlp.utils.DownloadError("This video is DRM protected")
        return request.url

    assert asyncio.run(_source([_reupload()], download).download(_request())) == REUPLOAD_URL


def test_should_report_protection_when_there_is_no_replacement() -> None:
    def download(request: DownloadRequest) -> str:
        is_original = request.url == PROTECTED_URL
        raise yt_dlp.utils.DownloadError("DRM protected" if is_original else "Sign in")

    with pytest.raises(TrackProtectedError):
        asyncio.run(_source([], download).download(_request()))


def test_should_keep_original_error_when_failure_is_not_drm() -> None:
    def download(request: DownloadRequest) -> str:
        raise yt_dlp.utils.DownloadError("HTTP Error 404")

    with pytest.raises(yt_dlp.utils.DownloadError, match="404"):
        asyncio.run(_source([_reupload()], download).download(_request()))
