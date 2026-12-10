import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from app.config import settings
from app.database import init_db, close_db
from app.routers import auth, chat, upload
from app.services import openclaw_client
from app.utils import create_app


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await init_db()
    # OpenClawClient não precisa de conexão persistente (usa HTTP)
    yield
    # Shutdown
    await close_db()


app = create_app()
app.router.lifespan_context = lifespan

# Routers
app.include_router(auth.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(upload.router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok", "database": "connected"}


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={"detail": "Erro interno do servidor"},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.environment == "development",
    )