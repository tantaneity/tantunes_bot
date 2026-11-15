import asyncio
import html
import io
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

from bot.emoji import MUSIC
from bot.repositories.stats import DownloadRepository, SearchRepository
from bot.repositories.user import NewUser, UserActivity, UserRepository

_SOURCE_NAME = {"soundcloud": "SoundCloud", "spotify": "Spotify", "youtube": "YouTube"}
CHART_DAYS = 14
TOP_LIMIT = 10
ACTIVE_WINDOWS: dict[str, timedelta] = {
    "24h": timedelta(days=1),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
}
SECONDS_PER_MINUTE = 60
SECONDS_PER_HOUR = 3600
SECONDS_PER_DAY = 86400


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _format_ago(moment: datetime | None, now: datetime) -> str:
    if moment is None:
        return "never"
    seconds = max(int((now - moment).total_seconds()), 0)
    if seconds < SECONDS_PER_HOUR:
        return f"{seconds // SECONDS_PER_MINUTE}m ago"
    if seconds < SECONDS_PER_DAY:
        return f"{seconds // SECONDS_PER_HOUR}h ago"
    return f"{seconds // SECONDS_PER_DAY}d ago"


def _format_user(user_id: int, username: str | None) -> str:
    if username:
        return f"@{html.escape(username)}"
    return f'<a href="tg://user?id={user_id}">id{user_id}</a>'


@dataclass
class StatsData:
    total_users: int
    total_downloads: int
    total_searches: int
    by_source: list[tuple[str, int]]
    dl_per_day: list[tuple[str, int]]
    users_per_day: list[tuple[str, int]]
    active_by_window: dict[str, int]
    top_users: list[UserActivity]
    new_users: list[NewUser]
    top_tracks: list[tuple[str | None, str | None, int]]


class StatsService:
    def __init__(
        self,
        user_repo: UserRepository,
        download_repo: DownloadRepository,
        search_repo: SearchRepository,
    ) -> None:
        self._user_repo = user_repo
        self._download_repo = download_repo
        self._search_repo = search_repo

    async def fetch(self) -> StatsData:
        now = _utc_now()
        since = now - timedelta(days=CHART_DAYS)
        (
            total_users,
            total_downloads,
            total_searches,
            by_source,
            dl_per_day,
            users_per_day,
            top_users,
            new_users,
            top_tracks,
            *active_counts,
        ) = await asyncio.gather(
            self._user_repo.count(),
            self._download_repo.count(),
            self._search_repo.count(),
            self._download_repo.by_source(),
            self._download_repo.per_day(since),
            self._user_repo.per_day(since),
            self._user_repo.top_active(TOP_LIMIT),
            self._user_repo.recent(TOP_LIMIT),
            self._download_repo.top_tracks(TOP_LIMIT),
            *(self._user_repo.active_count(now - window) for window in ACTIVE_WINDOWS.values()),
        )
        return StatsData(
            total_users=total_users,
            total_downloads=total_downloads,
            total_searches=total_searches,
            by_source=by_source,
            dl_per_day=dl_per_day,
            users_per_day=users_per_day,
            active_by_window=dict(zip(ACTIVE_WINDOWS, active_counts)),
            top_users=top_users,
            new_users=new_users,
            top_tracks=top_tracks,
        )

    def _fill_days(
        self, data: list[tuple[str, int]], days: int = CHART_DAYS
    ) -> tuple[list[str], list[int]]:
        mapping = dict(data)
        labels, values = [], []
        for i in range(days - 1, -1, -1):
            day = (_utc_now() - timedelta(days=i)).strftime("%Y-%m-%d")
            labels.append((_utc_now() - timedelta(days=i)).strftime("%d.%m"))
            values.append(mapping.get(day, 0))
        return labels, values

    def _build_chart_sync(self, data: StatsData) -> bytes:
        labels_dl, values_dl = self._fill_days(data.dl_per_day)
        labels_u, values_u = self._fill_days(data.users_per_day)

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))
        fig.patch.set_facecolor("#1a1a2e")

        for ax in (ax1, ax2):
            ax.set_facecolor("#16213e")
            ax.tick_params(colors="#cccccc", labelsize=8)
            ax.spines[:].set_color("#333355")
            ax.yaxis.set_major_locator(ticker.MaxNLocator(integer=True))

        ax1.bar(labels_dl, values_dl, color="#7b68ee")
        ax1.set_title("downloads / day", color="#cccccc", fontsize=11)
        ax1.set_xticks(range(len(labels_dl)))
        ax1.set_xticklabels(labels_dl, rotation=45, ha="right")

        ax2.bar(labels_u, values_u, color="#48cae4")
        ax2.set_title("new users / day", color="#cccccc", fontsize=11)
        ax2.set_xticks(range(len(labels_u)))
        ax2.set_xticklabels(labels_u, rotation=45, ha="right")

        fig.tight_layout(pad=2)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
        plt.close(fig)
        buf.seek(0)
        return buf.read()

    async def build_chart(self, data: StatsData) -> bytes:
        return await asyncio.to_thread(self._build_chart_sync, data)

    def format_text(self, data: StatsData) -> str:
        by_source = "\n".join(
            f"  {_SOURCE_NAME.get(src, src)}: {count}"
            for src, count in data.by_source
        ) or "  —"
        active = " / ".join(
            f"{label} <b>{count}</b>" for label, count in data.active_by_window.items()
        )
        return (
            f"<b>tantunes stats</b>\n\n"
            f"👤 users: <b>{data.total_users}</b>\n"
            f"🔥 active: {active}\n"
            f"{MUSIC} sent: <b>{data.total_downloads}</b>\n"
            f"🔍 searches: <b>{data.total_searches}</b>\n\n"
            f"<b>by source</b>\n{by_source}"
        )

    def format_details(self, data: StatsData) -> str:
        now = _utc_now()
        top_users = "\n".join(
            f"{place}. {_format_user(user.user_id, user.username)} · "
            f"{user.downloads} sent · {user.searches} searches · "
            f"{_format_ago(user.last_active, now)}"
            for place, user in enumerate(data.top_users, start=1)
        ) or "  —"
        new_users = "\n".join(
            f"{_format_user(user.user_id, user.username)} · {_format_ago(user.first_seen, now)}"
            for user in data.new_users
        ) or "  —"
        top_tracks = "\n".join(
            f"{place}. {html.escape(performer or '?')} – {html.escape(title or '?')} · {count}"
            for place, (performer, title, count) in enumerate(data.top_tracks, start=1)
        ) or "  —"
        return (
            f"<b>top users</b>\n{top_users}\n\n"
            f"<b>new users</b>\n{new_users}\n\n"
            f"<b>top tracks</b>\n{top_tracks}"
        )
