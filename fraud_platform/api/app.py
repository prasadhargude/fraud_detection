"""
FastAPI Application Entrypoint
Creates and configures the FastAPI application instance.
"""
import os
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from ..config import settings
from .routes import router
from .stream_routes import stream_router, ws_router
from .analytics_routes import analytics_router
from .security import rate_limiter
from ..db.session import init_db
from ..audit.logger import audit_logger

HEAVY_RATE_PREFIXES = (
    "/datasets/upload",
    "/graph/build",
    "/evaluation/run",
    "/reports/generate",
    "/predict/batch",
)

def create_app() -> FastAPI:
    """Factory creating and configuring the FastAPI app."""
    # Ensure database tables and migrations exist
    init_db()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Fraud Intelligence Platform Enterprise v1.0",
        docs_url="/docs",
        redoc_url="/redoc"
    )

    # Restricted CORS origins from environment configuration (never wildcard *)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.get_cors_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key"],
    )

    @app.middleware("http")
    async def security_and_rate_limit_middleware(request: Request, call_next):
        rate_enabled = os.getenv(
            "FRAUD_RATE_LIMIT_ENABLED",
            str(settings.rate_limit_enabled)
        ).lower() in ("1", "true", "yes")

        if rate_enabled and request.method != "OPTIONS":
            client_ip = request.client.host if request.client else "unknown"
            path = request.url.path
            is_heavy = any(path.startswith(p) for p in HEAVY_RATE_PREFIXES)
            bucket = "heavy" if is_heavy else "default"
            limit_rpm = (
                int(os.getenv("FRAUD_RATE_LIMIT_HEAVY_RPM", str(settings.rate_limit_heavy_rpm)))
                if is_heavy
                else int(os.getenv("FRAUD_RATE_LIMIT_RPM", str(settings.rate_limit_default_rpm)))
            )
            allowed, retry_after = rate_limiter.check(client_ip, bucket, limit_rpm)
            if not allowed:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": f"Rate limit exceeded for {bucket} endpoints. Retry in {retry_after}s."},
                    headers={"Retry-After": str(retry_after)},
                )

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    # Include API routes
    app.include_router(router, prefix=settings.api_prefix)
    app.include_router(stream_router, prefix=settings.api_prefix)
    app.include_router(ws_router, prefix=settings.api_prefix)
    app.include_router(analytics_router, prefix=settings.api_prefix)

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        audit_logger.error(f"Unhandled exception on {request.method} {request.url.path}: {exc}", exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal server error occurred."}
        )

    return app

app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("fraud_platform.api.app:app", host="0.0.0.0", port=8000, reload=False)
