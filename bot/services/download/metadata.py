import os
import subprocess

import imageio_ffmpeg

_FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()
_STRIP_TIMEOUT_SECONDS = 60
_ANONYMOUS_MP3_ARGS = (
    "-map", "0:a",
    "-map_metadata", "-1",
    "-c", "copy",
    "-fflags", "+bitexact",
    "-flags:a", "+bitexact",
    "-id3v2_version", "0",
    "-write_xing", "0",
)


def strip_metadata(path: str) -> None:
    clean_path = f"{path}.clean.mp3"
    subprocess.run(
        [_FFMPEG_PATH, "-v", "error", "-y", "-i", path, *_ANONYMOUS_MP3_ARGS, clean_path],
        check=True,
        timeout=_STRIP_TIMEOUT_SECONDS,
    )
    os.replace(clean_path, path)
