import asyncio
import dataclasses
import logging
import os
import re

import imageio_ffmpeg
import yt_dlp
from rapidfuzz import fuzz

from bot.services.download.base import DownloadSource
from bot.services.download.errors import TrackProtectedError
from bot.services.download.metadata import SUPPORTED_AUDIO_EXTENSIONS
from bot.services.download.request import DownloadRequest
from bot.services.search import SearchProvider, pick_soundcloud_candidate
from bot.services.search_urls import (
    SEARCH_PREFIXES,
    YOUTUBE_SEARCH_PREFIX,
    build_youtube_search_url,
)

_FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()
_SEARCH_PREFIX_RE = re.compile(rf"^({'|'.join(SEARCH_PREFIXES)})\d*:")
_BROAD_RESULTS = 5
_DURATION_TOLERANCE = 0.15
_PREFERRED_QUALITY = "128"
_KEEP_AAC_AND_MP3_ELSE_MP3 = "m4a>m4a/mp3>mp3/mp3"
_YOUTUBE_SEARCH_RE = re.compile(rf"^{YOUTUBE_SEARCH_PREFIX}\d*:")
_SOUNDCLOUD_CANDIDATES = 5
_DRM_ERROR_MARKER = "DRM protected"

logger = logging.getLogger(__name__)


def _score_entry(
    entry: dict,
    expected_title: str,
    expected_artist: str,
    expected_duration: int,
) -> float:
    result_title = (entry.get("title") or "").lower()
    title_score = fuzz.token_sort_ratio(expected_title.lower(), result_title) / 100

    uploader = (entry.get("uploader") or entry.get("channel") or "").lower()
    artist_score = fuzz.partial_ratio(expected_artist.lower(), uploader) / 100

    if expected_duration > 0:
        duration = entry.get("duration") or 0
        delta_ratio = abs(duration - expected_duration) / expected_duration
        duration_score = max(0.0, 1.0 - delta_ratio / _DURATION_TOLERANCE)
    else:
        duration_score = 0.5

    return duration_score * 0.55 + title_score * 0.35 + artist_score * 0.10


class YtDlpDownloadSource(DownloadSource):
    def __init__(self, soundcloud: SearchProvider) -> None:
        self._soundcloud = soundcloud

    def can_handle(self, request: DownloadRequest) -> bool:
        return True

    async def download(self, request: DownloadRequest) -> str:
        request = await self._prefer_soundcloud(request)
        try:
            return await asyncio.to_thread(self._download_sync, request)
        except yt_dlp.utils.DownloadError as error:
            if _DRM_ERROR_MARKER not in str(error):
                raise
            return await self._download_replacement(request, error)

    async def _download_replacement(
        self, request: DownloadRequest, drm_error: yt_dlp.utils.DownloadError
    ) -> str:
        search_url = build_youtube_search_url(request.expected_artist, request.expected_title)
        logger.info("%s is DRM protected, looking for %r elsewhere", request.url, search_url)
        replacement = await self._prefer_soundcloud(dataclasses.replace(request, url=search_url))
        try:
            return await asyncio.to_thread(self._download_sync, replacement)
        except yt_dlp.utils.DownloadError as error:
            logger.warning("No replacement for %s: %s", request.url, error)
            raise TrackProtectedError(request.url) from drm_error

    async def _prefer_soundcloud(self, request: DownloadRequest) -> DownloadRequest:
        if not _YOUTUBE_SEARCH_RE.match(request.url) or request.expected_duration <= 0:
            return request
        term = _YOUTUBE_SEARCH_RE.sub("", request.url, count=1)
        try:
            candidates = await self._soundcloud.search(term, _SOUNDCLOUD_CANDIDATES)
        except yt_dlp.utils.DownloadError:
            logger.warning("SoundCloud lookup failed for %r, falling back to YouTube", term, exc_info=True)
            return request
        candidate = pick_soundcloud_candidate(candidates, request.expected_duration, term)
        if candidate is None:
            return request
        logger.info("Using SoundCloud %s instead of %s", candidate.url, request.url)
        return dataclasses.replace(request, url=candidate.url)

    def _resolve_search_url(self, request: DownloadRequest) -> str:
        url = request.url
        if not _SEARCH_PREFIX_RE.match(url):
            return url

        broad_url = _SEARCH_PREFIX_RE.sub(lambda m: f"{m.group(1)}{_BROAD_RESULTS}:", url)
        ydl_opts = {"quiet": True, "no_warnings": True, "extract_flat": True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(broad_url, download=False)

        entries = (info or {}).get("entries") or []
        if not entries:
            return url

        if request.expected_title or request.expected_duration:
            scored = [
                (
                    _score_entry(
                        entry,
                        request.expected_title,
                        request.expected_artist,
                        request.expected_duration,
                    ),
                    index,
                    entry,
                )
                for index, entry in enumerate(entries)
            ]
            scored.sort(key=lambda item: item[0], reverse=True)
            best_score, _, best = scored[0]
            logger.debug("Best match for %r: %r (score=%.2f)", url, best.get("title"), best_score)
            return self._entry_url(best, url)

        return self._entry_url(entries[0], url)

    def _entry_url(self, entry: dict, fallback: str) -> str:
        video_id = entry.get("id", "")
        return (
            entry.get("webpage_url")
            or (f"https://www.youtube.com/watch?v={video_id}" if video_id else "")
            or fallback
        )

    def _download_sync(self, request: DownloadRequest) -> str:
        url = self._resolve_search_url(request)
        output_dir = request.output_dir
        on_progress = request.on_progress
        last_bucket = [-1]

        def _hook(status: dict) -> None:
            if on_progress is None or status.get("status") != "downloading":
                return
            total = status.get("total_bytes") or status.get("total_bytes_estimate")
            downloaded = status.get("downloaded_bytes", 0)
            if not total:
                return
            percent = int(downloaded / total * 100)
            bucket = percent // 10
            if bucket != last_bucket[0]:
                last_bucket[0] = bucket
                on_progress(min(percent, 99))

        ydl_opts = {
            "format": "bestaudio[ext=m4a]/bestaudio[ext=mp3]/bestaudio",
            "outtmpl": os.path.join(output_dir, "%(id)s.%(ext)s"),
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": _KEEP_AAC_AND_MP3_ELSE_MP3,
                    "preferredquality": _PREFERRED_QUALITY,
                }
            ],
            "ffmpeg_location": _FFMPEG_PATH,
            "concurrent_fragment_downloads": 4,
            "quiet": True,
            "no_warnings": True,
            "noprogress": on_progress is None,
            "progress_hooks": [_hook] if on_progress is not None else [],
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        for filename in os.listdir(output_dir):
            if filename.endswith(SUPPORTED_AUDIO_EXTENSIONS):
                return os.path.join(output_dir, filename)

        raise FileNotFoundError(f"audio not found in {output_dir} after downloading {url}")
