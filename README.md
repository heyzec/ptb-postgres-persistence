# ptb-postgres-persistence

PostgreSQL persistence backend for python-telegram-bot.

Similar to [postgres_persistence by ptbcontrib](https://github.com/python-telegram-bot/ptbcontrib/tree/main/ptbcontrib/postgres_persistence), but data stored is introspectable.
Chat, user and bot data are stored in separate rows and queryable with SQL.

Persistent callback data is not supported.

## Usage

Ensure PostgreSQL version is 15 or newer.

1. Create table using [schema.sql](./schema.sql).

2. Use in app code:
```python
from telegram.ext import Application

from ptb_postgres_persistence import PostgresPersistence

# Your PostgreSQL database URL
persistence = PostgresPersistence("postgresql://user@localhost:5432/dbname")

application = Application.builder().token("YOUR_BOT_TOKEN").persistence(persistence=persistence).build()
```
