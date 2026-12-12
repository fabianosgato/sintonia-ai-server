from app.database import engine
from sqlalchemy import text
import asyncio

async def check():
    async with engine.begin() as conn:
        result = await conn.execute(text('SELECT id, session_id, role, LENGTH(content) as content_len, content FROM messages WHERE id = 108'))
        row = result.fetchone()
        if row:
            print(f'ID: {row[0]}')
            print(f'Session: {row[1]}')
            print(f'Role: {row[2]}')
            print(f'Content Length: {row[3]}')
            print(f'Content: {row[4]}')
        else:
            print('Message 108 not found')

asyncio.run(check())