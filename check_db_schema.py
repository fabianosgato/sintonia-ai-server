from app.database import engine
from sqlalchemy import text
import asyncio

async def check():
    async with engine.begin() as conn:
        # Check column type
        result = await conn.execute(text('SELECT COLUMN_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME="messages" AND COLUMN_NAME="content"'))
        print('Column type:', result.fetchone())
        
        # Also check max length allowed
        result = await conn.execute(text('SELECT CHARACTER_MAXIMUM_LENGTH FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME="messages" AND COLUMN_NAME="content"'))
        print('Max length:', result.fetchone())

asyncio.run(check())