from app.database import engine
from sqlalchemy import text
import asyncio

async def check():
    async with engine.begin() as conn:
        # Check chunks for the session
        result = await conn.execute(text("SELECT id, session_id, document_name, chunk_index, LEFT(content, 80) as preview FROM document_chunks WHERE session_id = '484e00f5-f093-457e-a2f2-10bb8cd0a085'"))
        chunks = result.fetchall()
        print(f'Chunks for session 484e...: {len(chunks)}')
        for c in chunks:
            print(f'  {c}')
        
        # Check all sessions with chunks
        result = await conn.execute(text("SELECT session_id, document_name, COUNT(*) as count FROM document_chunks GROUP BY session_id, document_name"))
        all_chunks = result.fetchall()
        print(f'\nAll chunks by session:')
        for c in all_chunks:
            print(f'  Session: {c[0][:8]}... | Doc: {c[1]} | Count: {c[2]}')

asyncio.run(check())