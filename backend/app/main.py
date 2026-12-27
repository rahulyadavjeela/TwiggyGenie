from contextlib import asynccontextmanager
import uuid
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.auth import router as auth_router
from app.config import ALLOWED_ORIGINS
from app.db import init_db
from app.llm_provider import get_llm_status
from app.mcp_server import create_authenticated_mcp_app, mcp
from app.routes_chat import router as chat_router
from app.routes_commerce import router as commerce_router
from app.security import SlidingWindowRateLimiter, emit_audit_event

_rate_limiter = SlidingWindowRateLimiter(max_requests=120, window_seconds=60)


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


@app.middleware("http")
async def security_and_correlation_middleware(request, call_next):
    cid = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    path = request.url.path
    if path.startswith(("/api/auth", "/api/chat", "/mcp")):
        client_ip = request.client.host if request.client else "unknown"
        if not _rate_limiter.allow(f"{client_ip}:{path}"):
            emit_audit_event("rate_limit_exceeded", outcome="blocked", meta={"path": path})
            return JSONResponse(
                {"detail": "Rate limit exceeded. Please retry shortly."},
                status_code=429,
                headers={"Retry-After": "60", "X-Correlation-ID": cid},
            )
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = cid
    if path.startswith(("/api/auth", "/api/orders", "/mcp")):
        emit_audit_event(
            "http_request",
            outcome="ok" if response.status_code < 400 else "error",
            meta={"method": request.method, "path": path, "status": response.status_code, "cid": cid},
        )
    return response


@app.get("/health")
def health():
    from app.config import DB_PATH
    from app.db import get_conn
    conn = get_conn()
    try:
        r_count = conn.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0]
        d_count = conn.execute("SELECT COUNT(*) FROM dishes").fetchone()[0]
    finally:
        conn.close()
    llm = get_llm_status()
    return {
        "status": "ok",
        "service": "twiggy-genie-v2",
        "restaurants": r_count,
        "dishes": d_count,
        "agent_mode": llm.provider,
        "llm_model": llm.model,
        "llm_configured": llm.configured,
        "rate_limiter": "active",
        "storage": "ephemeral-tmp-sqlite" if DB_PATH.startswith("/tmp") else "persistent-sqlite",
    }


app.mount("/", create_authenticated_mcp_app())
