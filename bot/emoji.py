def _e(emoji_id: str, fallback: str) -> str:
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'


MUSIC = _e("5352857362078117231", "🎵")
CLOCK = _e("5350462668702496711", "⏱")
DOWNLOAD = _e("5350374905340770766", "⬇")
PROCESSING = _e("5353025909479715412", "⏳")
ERROR = _e("5350561938281607564", "❌")

MUSIC_EMOJI_ID = "5352857362078117231"
MUSIC_FALLBACK = "🎵"
DOWNLOAD_EMOJI_ID = "5350374905340770766"
