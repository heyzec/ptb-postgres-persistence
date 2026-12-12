import asyncio
from collections.abc import Awaitable, Callable

from ptb_postgres_persistence import PostgresPersistence

CHAT_ID = 7
USER_ID = 42


def save_and_load[T](
    db_url: str,
    save: Callable[[PostgresPersistence], Awaitable[None]],
    load: Callable[[PostgresPersistence], Awaitable[T]],
) -> T:
    """Mimic a restart by saving with one instance then loading with another."""
    asyncio.run(save(PostgresPersistence(db_url)))
    return asyncio.run(load(PostgresPersistence(db_url)))


def test_user_data_survives_restart(db_url: str):
    async def save(p: PostgresPersistence):
        await p.update_user_data(USER_ID, {"name": "alice"})

    async def load(p: PostgresPersistence):
        return await p.get_user_data()

    data = save_and_load(db_url, save, load)

    assert data[USER_ID] == {"name": "alice"}


def test_chat_data_survives_restart(db_url: str):
    async def save(p: PostgresPersistence):
        await p.update_chat_data(CHAT_ID, {"topic": "news"})

    async def load(p: PostgresPersistence):
        return await p.get_chat_data()

    data = save_and_load(db_url, save, load)

    assert data[CHAT_ID] == {"topic": "news"}


def test_bot_data_survives_restart(db_url: str):
    async def save(p: PostgresPersistence):
        await p.update_bot_data({"version": 3})

    async def load(p: PostgresPersistence):
        return await p.get_bot_data()

    data = save_and_load(db_url, save, load)

    assert data == {"version": 3}


def test_conversation_survives_restart(db_url: str):
    async def save(p: PostgresPersistence):
        await p.update_conversation("convo", (CHAT_ID, USER_ID), 0)

    async def load(p: PostgresPersistence):
        return await p.get_conversations("convo")

    data = save_and_load(db_url, save, load)

    assert data == {(CHAT_ID, USER_ID): 0}


def test_ended_conversation_is_deleted(db_url: str):
    async def save(p: PostgresPersistence):
        await p.update_conversation("convo", (CHAT_ID, USER_ID), 0)
        await p.update_conversation("convo", (CHAT_ID, USER_ID), None)

    async def load(p: PostgresPersistence):
        return await p.get_conversations("convo")

    data = save_and_load(db_url, save, load)

    assert data == {}
