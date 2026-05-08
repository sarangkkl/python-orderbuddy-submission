from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.core.exception_handlers import register_exception_handlers
from app.core.logging import setup_logging
from app.core.middleware import RequestContextMiddleware
from app.database import connect_db, disconnect_db


@asynccontextmanager
async def lifespan(app: FastAPI):  # pragma: no cover
    settings = get_settings()
    await connect_db(settings)
    yield
    await disconnect_db()


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        debug=settings.DEBUG,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)

    from app.domains.orders.routes import router as orders_router

    app.include_router(
        orders_router, prefix=f"{settings.API_PREFIX}/orders", tags=["Orders"]
    )

    return app
