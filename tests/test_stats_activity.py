import asyncio
import tempfile
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.models.base import Base
from bot.models.entities import Download, Search, User
from bot.repositories.stats import DownloadRepository, SearchRepository
from bot.repositories.user import UserRepository
from bot.services.stats import StatsService, _format_ago

NOW = datetime(2026, 11, 15, 12, 0)


async def _fetch_stats_for_seeded_db():
    database_dir = tempfile.mkdtemp()
    engine = create_async_engine(f"sqlite+aiosqlite:///{database_dir}/stats.db")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine)
    async with session_factory() as session:
        session.add_all([
            User(user_id=1, username="heavy", first_seen=NOW - timedelta(days=40)),
            User(user_id=2, username=None, first_seen=NOW - timedelta(hours=2)),
            User(user_id=3, username="lurker", first_seen=NOW - timedelta(days=3)),
            Download(user_id=1, source="spotify", performer="A", title="X", created_at=NOW - timedelta(days=20)),
            Download(user_id=1, source="spotify", performer="A", title="X", created_at=NOW - timedelta(hours=1)),
            Download(user_id=2, source="youtube", performer="B", title="Y", created_at=NOW - timedelta(days=2)),
            Search(user_id=3, query="q", created_at=NOW - timedelta(hours=5)),
        ])
        await session.flush()
        await UserRepository(session).get_or_create(3, "renamed")
        await session.commit()
    async with session_factory() as session:
        service = StatsService(UserRepository(session), DownloadRepository(session), SearchRepository(session))
        return await service.fetch()


def test_should_rank_users_by_downloads_when_fetching_stats():
    data = asyncio.run(_fetch_stats_for_seeded_db())
    assert [user.user_id for user in data.top_users] == [1, 2, 3]
    assert data.top_users[0].downloads == 2
    assert data.top_users[2].username == "renamed"
    assert data.top_users[2].last_active == NOW - timedelta(hours=5)
    assert data.top_tracks[0] == ("A", "X", 2)
    assert data.new_users[0].user_id == 2


def test_should_format_relative_time_when_activity_is_known():
    assert _format_ago(NOW - timedelta(minutes=5), NOW) == "5m ago"
    assert _format_ago(NOW - timedelta(hours=3), NOW) == "3h ago"
    assert _format_ago(NOW - timedelta(days=2), NOW) == "2d ago"
    assert _format_ago(None, NOW) == "never"


if __name__ == "__main__":
    test_should_rank_users_by_downloads_when_fetching_stats()
    test_should_format_relative_time_when_activity_is_known()
