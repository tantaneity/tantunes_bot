from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select, union
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from bot.models.entities import Download, Search, User
from bot.repositories.base import BaseRepository


@dataclass(frozen=True)
class UserActivity:
    user_id: int
    username: str | None
    downloads: int
    searches: int
    last_active: datetime | None


@dataclass(frozen=True)
class NewUser:
    user_id: int
    username: str | None
    first_seen: datetime


class UserRepository(BaseRepository):
    async def get(self, user_id: int) -> User | None:
        result = await self._session.execute(
            select(User).where(User.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_or_create(self, user_id: int, username: str | None) -> User:
        stmt = (
            sqlite_insert(User)
            .values(
                user_id=user_id,
                username=username,
                first_seen=datetime.now(timezone.utc).replace(tzinfo=None),
            )
            .on_conflict_do_update(index_elements=["user_id"], set_={"username": username})
        )
        await self._session.execute(stmt)
        return await self.get(user_id)

    async def count(self) -> int:
        result = await self._session.execute(select(func.count()).select_from(User))
        return result.scalar_one()

    async def per_day(self, since: datetime) -> list[tuple[str, int]]:
        result = await self._session.execute(
            select(
                func.strftime("%Y-%m-%d", User.first_seen).label("day"),
                func.count().label("cnt"),
            )
            .where(User.first_seen >= since)
            .group_by("day")
            .order_by("day")
        )
        return [(row.day, row.cnt) for row in result]

    async def active_count(self, since: datetime) -> int:
        active_user_ids = union(
            select(Download.user_id).where(Download.created_at >= since),
            select(Search.user_id).where(Search.created_at >= since),
        ).subquery()
        result = await self._session.execute(
            select(func.count())
            .select_from(active_user_ids)
            .where(active_user_ids.c.user_id.is_not(None))
        )
        return result.scalar_one()

    async def top_active(self, limit: int) -> list[UserActivity]:
        downloads = (
            select(
                Download.user_id,
                func.count().label("total"),
                func.max(Download.created_at).label("last_at"),
            )
            .group_by(Download.user_id)
            .subquery()
        )
        searches = (
            select(
                Search.user_id,
                func.count().label("total"),
                func.max(Search.created_at).label("last_at"),
            )
            .group_by(Search.user_id)
            .subquery()
        )
        download_total = func.coalesce(downloads.c.total, 0)
        search_total = func.coalesce(searches.c.total, 0)
        result = await self._session.execute(
            select(
                User.user_id,
                User.username,
                download_total.label("downloads"),
                search_total.label("searches"),
                downloads.c.last_at.label("last_download_at"),
                searches.c.last_at.label("last_search_at"),
            )
            .outerjoin(downloads, downloads.c.user_id == User.user_id)
            .outerjoin(searches, searches.c.user_id == User.user_id)
            .order_by(download_total.desc(), search_total.desc())
            .limit(limit)
        )
        return [
            UserActivity(
                user_id=row.user_id,
                username=row.username,
                downloads=row.downloads,
                searches=row.searches,
                last_active=_latest(row.last_download_at, row.last_search_at),
            )
            for row in result
        ]

    async def recent(self, limit: int) -> list[NewUser]:
        result = await self._session.execute(
            select(User.user_id, User.username, User.first_seen)
            .order_by(User.first_seen.desc())
            .limit(limit)
        )
        return [
            NewUser(user_id=row.user_id, username=row.username, first_seen=row.first_seen)
            for row in result
        ]


def _latest(*moments: datetime | None) -> datetime | None:
    return max((moment for moment in moments if moment is not None), default=None)
