_TELEGRAM_THUMBNAIL_SIZE_ID = "t300x300"


def pick_thumbnail(entry: dict) -> str:
    thumbnails = entry.get("thumbnails") or []
    sized = next((item["url"] for item in thumbnails if item.get("id") == _TELEGRAM_THUMBNAIL_SIZE_ID), None)
    return sized or entry.get("thumbnail") or ""
