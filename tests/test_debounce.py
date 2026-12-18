import asyncio

from bot.services.debounce import LatestOnlyDebouncer

PAUSE_SECONDS = 0.05
KEYSTROKE_GAP_SECONDS = 0.01


async def _type(debouncer: LatestOnlyDebouncer, user_id: int, tokens: list[str]) -> list[bool]:
    tasks = []
    for token in tokens:
        tasks.append(asyncio.create_task(debouncer.is_latest_after_pause(user_id, token)))
        await asyncio.sleep(KEYSTROKE_GAP_SECONDS)
    return await asyncio.gather(*tasks)


def test_should_search_only_last_query_when_user_types_fast():
    assert asyncio.run(_type(LatestOnlyDebouncer(PAUSE_SECONDS), 1, ["b", "bl", "bla"])) == [False, False, True]


def test_should_keep_users_independent_when_two_type_at_once():
    async def scenario() -> tuple[list[bool], list[bool]]:
        debouncer = LatestOnlyDebouncer(PAUSE_SECONDS)
        return tuple(await asyncio.gather(_type(debouncer, 1, ["a", "ab"]), _type(debouncer, 2, ["x"])))

    first, second = asyncio.run(scenario())
    assert (first, second) == ([False, True], [True])
