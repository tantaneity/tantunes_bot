import os
import subprocess

import imageio_ffmpeg

_FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()
_STRIP_TIMEOUT_SECONDS = 60
_COMMON_ARGS = (
    "-map", "0:a",
    "-map_metadata", "-1",
    "-map_chapters", "-1",
    "-c", "copy",
    "-fflags", "+bitexact",
    "-flags:a", "+bitexact",
)
_CONTAINER_ARGS = {
    ".mp3": ("-id3v2_version", "0", "-write_xing", "0", "-f", "mp3"),
    ".m4a": ("-movflags", "+faststart", "-f", "ipod"),
}
SUPPORTED_AUDIO_EXTENSIONS = tuple(_CONTAINER_ARGS)


def strip_metadata(path: str) -> None:
    extension = os.path.splitext(path)[1].lower()
    clean_path = f"{path}.clean{extension}"
    subprocess.run(
        [_FFMPEG_PATH, "-v", "error", "-y", "-i", path, *_COMMON_ARGS, *_CONTAINER_ARGS[extension], clean_path],
        check=True,
        timeout=_STRIP_TIMEOUT_SECONDS,
    )
    os.replace(clean_path, path)
