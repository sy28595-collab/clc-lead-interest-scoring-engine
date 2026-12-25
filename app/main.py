from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.ai.ai_evaluator import AIEvaluator
from app.ai.provider_factory import create_ai_provider
from app.api.routes import router
from app.core.config import settings
from app.core.logging_config import configure_logging
from app.database.migrations import migrate_database
from app.database.session import engine
from app.database import models

logger = configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):

    migrate_database(engine)

    provider = create_ai_provider()

    app.state.ai_evaluator = AIEvaluator(provider)

    logger.info(
        "Application started. Provider: %s",
        settings.LLM_PROVIDER,
    )

    yield

    engine.dispose()

    logger.info("Application shutdown complete.")


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "AI-powered backend engine for company lead "
        "interest and joining intent evaluation."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

@app.middleware("http")
async def limit_request_body_size(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            request_size = int(content_length)
        except ValueError:
            return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header."})
        if request_size < 0:
            return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header."})
        if request_size > settings.MAX_REQUEST_BODY_BYTES:
            return JSONResponse(status_code=413, content={"detail": "Request body is too large."})
    return await call_next(request)


app.include_router(router)


@app.get("/")
def root():
    return {
        "message": f"{settings.APP_NAME} API is running",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
    }
