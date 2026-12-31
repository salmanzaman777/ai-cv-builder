"""Run once before the first use:  python -m app.setup_db"""

import asyncio

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.config import load_settings
from app.store import Store, open_pool


async def main() -> None:
    """Make the app's tables and LangGraph's tables. Safe to run again."""
    async with open_pool(load_settings().database_url) as pool:
        await Store(pool).make_tables()
        await AsyncPostgresSaver(pool).setup()
    print("The tables are ready.")


if __name__ == "__main__":
    asyncio.run(main())
