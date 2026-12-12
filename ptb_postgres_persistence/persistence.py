import json
import logging
import re
from enum import StrEnum
from typing import Any, override

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, scoped_session, sessionmaker
from telegram.ext import DictPersistence


class DataType(StrEnum):
    USER = "user"
    CHAT = "chat"
    BOT = "bot"
    CONV = "conversation"


DEFAULT_TABLE_NAME = "persistence"


class PostgresPersistence(DictPersistence):
    def _fetch_data_json(self, kind: DataType):
        query = f"""
        SELECT user_id, chat_id, conversation_name, data FROM {self._table_name}
        WHERE kind = :kind"""
        self.logger.debug(f"Fetching data for type: {kind}")
        rows = self._session.execute(
            text(query),
            {"kind": kind.value},
        ).all()
        data: dict[Any, Any]
        if kind == DataType.USER:
            data = {user_id: data for (user_id, *_, data) in rows}
        elif kind == DataType.CHAT:
            data = {chat_id: data for (_, chat_id, *_, data) in rows}
        elif kind == DataType.BOT:
            if len(rows) > 0:
                data = rows[0][3]
            else:
                data = {}
        elif kind == DataType.CONV:
            data = {}
            for user_id, chat_id, conversation_name, state in rows:
                data.setdefault(conversation_name, {})[json.dumps((chat_id, user_id))] = (
                    state
                )

        return json.dumps(data)

    def __init__(
        self,
        url: str | None = None,
        session: scoped_session[Session] | None = None,
        table_name: str = DEFAULT_TABLE_NAME,
        **kwargs,
    ) -> None:
        self._session: scoped_session[Session]
        self.logger: logging.Logger = logging.getLogger(__name__)

        # Validate table name first before interpolating into SQL
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table_name):
            raise ValueError(f"Invalid table name: {table_name!r}")
        self._table_name: str = table_name

        if url:
            if not url.startswith("postgresql://"):
                raise TypeError(f"{url} isn't a valid PostgreSQL database URL.")
            engine = create_engine(url, client_encoding="utf8", pool_pre_ping=True)
            self._session = scoped_session(sessionmaker(bind=engine, autoflush=False))
        elif session:
            if not isinstance(session, scoped_session):  # pyright: ignore[reportUnnecessaryIsInstance]
                raise TypeError(
                    "session must needs to be `sqlalchemy.orm.scoped_session` object"
                )  # pyright: ignore[reportUnreachable]
            self._session = session
        else:
            raise TypeError("You must need to provide either url or session.")

        try:
            user_data_json = self._fetch_data_json(DataType.USER)
            chat_data_json = self._fetch_data_json(DataType.CHAT)
            bot_data_json = self._fetch_data_json(DataType.BOT)
            conversations_json = self._fetch_data_json(DataType.CONV)

            super().__init__(
                **kwargs,
                chat_data_json=chat_data_json,
                user_data_json=user_data_json,
                bot_data_json=bot_data_json,
                conversations_json=conversations_json,
            )
        finally:
            self._session.remove()

    async def save_to_database(
        self,
        kind: DataType,
        data: dict[Any, Any] | int | None,
        user_id: int | None = None,
        chat_id: int | None = None,
        conversation_name: str | None = None,
    ):
        if kind == DataType.CONV and data is None:
            self.logger.debug(
                f"Deleting conversation state: {user_id=} {chat_id=} {conversation_name=}"
            )
            query = f"""
            DELETE FROM {self._table_name}
            WHERE kind = :kind AND user_id = :user_id AND chat_id = :chat_id AND conversation_name = :conversation_name"""
            self._session.execute(
                text(query),
                {
                    "kind": kind.value,
                    "user_id": user_id,
                    "chat_id": chat_id,
                    "conversation_name": conversation_name,
                },
            )
        else:
            query = f"""
            INSERT INTO {self._table_name} (kind, user_id, chat_id, conversation_name, data)
            VALUES (:kind, :user_id, :chat_id, :conversation_name, :jsondata)
            ON CONFLICT ON CONSTRAINT kind_ids_key
            DO UPDATE SET data = :jsondata"""
            self.logger.debug(
                f"Updating data: {kind=} {user_id=} {chat_id=} {conversation_name=} {data=}"
            )
            self._session.execute(
                text(query),
                {
                    "kind": kind.value,
                    "user_id": user_id,
                    "chat_id": chat_id,
                    "conversation_name": conversation_name,
                    "jsondata": json.dumps(data),
                },
            )
        self._session.commit()

    @override
    async def update_user_data(self, user_id: int, data: dict[Any, Any]) -> None:
        await super().update_user_data(user_id, data)
        await self.save_to_database(DataType.USER, data=data, user_id=user_id)

    @override
    async def update_chat_data(self, chat_id: int, data: dict[Any, Any]) -> None:
        await super().update_chat_data(chat_id, data)
        await self.save_to_database(DataType.CHAT, data=data, chat_id=chat_id)

    @override
    async def update_bot_data(self, data: dict[Any, Any]) -> None:
        await super().update_bot_data(data)
        await self.save_to_database(DataType.BOT, data=data)

    @override
    async def update_conversation(
        self, name: str, key: tuple[int | str, ...], new_state: object | None
    ) -> None:
        await super().update_conversation(name, key, new_state)
        assert len(key) == 2, (
            "PostgresPersistence requires ConversationHandler to set per_user and per_chat to True"
        )
        chat_id, user_id = key
        assert isinstance(user_id, int)
        assert isinstance(chat_id, int)
        assert isinstance(new_state, (dict, int)) or new_state is None
        await self.save_to_database(
            DataType.CONV,
            data=new_state,
            user_id=user_id,
            chat_id=chat_id,
            conversation_name=name,
        )
