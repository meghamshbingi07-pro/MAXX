import asyncio
import os
import sys
from pathlib import Path

# Add backend directory to path if running script directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings
import asyncpg


async def main():
    db_url = settings.DATABASE_URL or os.getenv("DATABASE_URL", "")
    if not db_url:
        print("DATABASE_URL is not set. Please configure it in your environment or .env file.")
        return

    # Clean SQLAlchemy async prefix for native asyncpg connection if present
    asyncpg_url = db_url.replace("postgresql+asyncpg://", "postgresql://")

    try:
        conn = await asyncpg.connect(asyncpg_url)
    except Exception as e:
        print(f"Failed to connect to database: {e}")
        return

    try:
        rows = await conn.fetch(
            "SELECT schemaname, tablename FROM pg_tables "
            "WHERE schemaname NOT IN ('pg_catalog', 'information_schema') "
            "ORDER BY schemaname, tablename"
        )

        if not rows:
            print("No user tables found.")
        else:
            for r in rows:
                print(f"{r['schemaname']}.{r['tablename']}")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
