from typing import Any

from yt_dlp.extractor.soundcloud import SoundcloudSearchIE

DRM_FLAG = "is_drm_protected"
_ENCRYPTED_PROTOCOL_PREFIXES = ("ctr-", "cbc-")


def is_drm_protected(track: dict[str, Any]) -> bool:
    transcodings = (track.get("media") or {}).get("transcodings") or []
    protocols = [(item.get("format") or {}).get("protocol") or "" for item in transcodings]
    return bool(protocols) and all(
        protocol.startswith(_ENCRYPTED_PROTOCOL_PREFIXES) for protocol in protocols
    )


class SoundCloudSearchExtractor(SoundcloudSearchIE):
    def _extract_info_dict(self, info: dict[str, Any], *args: Any, **kwargs: Any) -> dict[str, Any]:
        entry = super()._extract_info_dict(info, *args, **kwargs)
        return {**entry, DRM_FLAG: is_drm_protected(info)}
