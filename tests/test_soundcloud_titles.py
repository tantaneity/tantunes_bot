import pytest

from bot.utils.artwork import pick_thumbnail
from bot.utils.text import clean_soundcloud_track


@pytest.mark.parametrize(
    ("raw_title", "uploader", "expected"),
    [
        ("Crystal Castles - Leni", "Crystal Castles", ("Crystal Castles", "Leni")),
        ("Crystal Castles - Kerosene", "gotsawe", ("Crystal Castles", "Kerosene")),
        ("bladee- Rain Check (prod. яɨρ)", "BLADEE", ("bladee", "Rain Check")),
        ("Vanished - Crystal Castles", "Crystal Castles", ("Crystal Castles", "Vanished")),
        ("BUCKSHOT & FAKEMINK - FEVER (PROD. OSCAR18 + GRIMOIRE)", "BUCKSHOT", ("BUCKSHOT & FAKEMINK", "FEVER")),
        ("Ginseng Strip 2002 // prod by yung gud", "YUNG LEAN", ("YUNG LEAN", "Ginseng Strip 2002")),
        ("Kyoto Prod. Yung Gud", "YUNG LEAN", ("YUNG LEAN", "Kyoto")),
        ("Chiltern Firehouse .", "fakemink", ("fakemink", "Chiltern Firehouse")),
        ("finebyme_2.mp3", "Quadeca", ("Quadeca", "finebyme_2")),
        ("Yung Lean - Marble Phone (ft. Kreayshawn)", "YUNG LEAN", ("Yung Lean", "Marble Phone (ft. Kreayshawn)")),
        ("Fuck Mon Ordinateur (with Cannelle)", "Ninajirachi", ("Ninajirachi", "Fuck Mon Ordinateur (with Cannelle)")),
        ("Life 1 (where did the time go)", "Quadeca", ("Quadeca", "Life 1 (where did the time go)")),
        ("Track [FREE DL]", "someone", ("someone", "Track")),
        ("Anti-Hero", "Taylor Swift", ("Taylor Swift", "Anti-Hero")),
        ("Product", "artist", ("artist", "Product")),
    ],
)
def test_should_clean_title_and_find_artist_when_soundcloud_title_is_messy(raw_title, uploader, expected):
    assert clean_soundcloud_track(raw_title, uploader) == expected


def test_should_pick_telegram_sized_artwork_when_soundcloud_lists_sizes():
    entry = {
        "thumbnails": [
            {"id": "large", "url": "https://i1.sndcdn.com/a-large.jpg"},
            {"id": "t300x300", "url": "https://i1.sndcdn.com/a-t300x300.jpg"},
            {"id": "original", "url": "https://i1.sndcdn.com/a-original.png"},
        ]
    }
    assert pick_thumbnail(entry) == "https://i1.sndcdn.com/a-t300x300.jpg"


def test_should_return_empty_when_entry_has_no_artwork():
    assert pick_thumbnail({}) == ""
