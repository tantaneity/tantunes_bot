from bot.models.album import AlbumInfo
from bot.services.delivery.captions import CaptionRenderer


def test_should_not_mention_source_when_rendering_track() -> None:
    caption = CaptionRenderer().track("Artist", "Title")
    assert caption.endswith("<b>Artist — Title</b></a>")


def test_should_render_same_caption_when_albums_differ_only_by_source() -> None:
    captions = {
        CaptionRenderer().album(
            AlbumInfo(
                album_id="1",
                title="Title",
                artist="Artist",
                cover="",
                track_count=9,
                year="2025",
                source=source,
            ),
            0,
            1,
        )
        for source in ("soundcloud", "spotify")
    }
    assert len(captions) == 1
