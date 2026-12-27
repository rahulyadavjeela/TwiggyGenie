from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.auth import router as auth_router
from app.config import ALLOWED_ORIGINS
from app.db import init_db
from app.mcp_server import create_authenticated_mcp_app, mcp
from app.routes_chat import router as chat_router
from app.routes_commerce import router as commerce_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API & MCP Server",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(commerce_router)
app.include_router(chat_router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "twiggy-genie"}


app.mount("/mcp", create_authenticated_mcp_app())
