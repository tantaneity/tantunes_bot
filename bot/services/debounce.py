import asyncio


class LatestOnlyDebouncer:
    def __init__(self, delay_seconds: float) -> None:
        self._delay_seconds = delay_seconds
        self._latest: dict[int, str] = {}

    async def is_latest_after_pause(self, key: int, token: str) -> bool:
        self._latest[key] = token
        await asyncio.sleep(self._delay_seconds)
        if self._latest.get(key) != token:
            return False
        del self._latest[key]
        return True
