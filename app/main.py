from contextlib import asynccontextmanager

from fastapi import FastAPI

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

app.include_router(router)


@app.get("/")
def root():
    return {
        "message": f"{settings.APP_NAME} API is running",
        "environment": settings.APP_ENV,
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "environment": settings.APP_ENV,
    }
