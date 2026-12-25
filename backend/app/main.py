from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import meta, summary, transactions


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="myPath Money API",
        version="0.1.0",
        description="Personal Money Tracking API — iPhone Shortcuts ingestion + Budget Engine.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/", tags=["health"])
    def root() -> dict[str, str]:
        return {"app": "myPath Money API", "status": "ok", "docs": "/docs"}

    @app.get("/health", tags=["health"])
    def healthcheck() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(transactions.router)
    app.include_router(summary.router)
    app.include_router(meta.router)

    return app


app = create_app()
