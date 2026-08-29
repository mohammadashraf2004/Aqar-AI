"""FastAPI application entrypoint.

Additive migration (D10): the legacy RAG routers keep working on
``app.state`` clients while the new real-estate API is built alongside.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from core.config import get_settings
from core.errors import install_error_handlers
from core.http_security import BodySizeLimitMiddleware, SecurityHeadersMiddleware
from core.logging import configure_logging, get_logger
from core.middleware import RequestContextMiddleware
from core.observability import configure_langsmith
from database.session import dispose_engine, get_sessionmaker
from stores.llm.LLMProviderFactory import LLMProviderFactory
from stores.llm.templates.template_parser import TemplateParser
from stores.vectordb.VectorDBProviderFactory import VectorDBProviderFactory
from utils.metrics import setup_metrics

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings)
    # Refuse to start on an unsafe production configuration rather than
    # silently serving with CORS "*", DEBUG on or a placeholder JWT secret
    # (security spec §44, §60, §5).
    settings.validate_production()
    for issue in settings.production_issues():
        if not settings.is_prod:
            logger.warning("config.not_production_ready", issue=issue)
    configure_langsmith()

    # Shared async session factory (new + legacy code).
    app.db_client = get_sessionmaker()

    llm_factory = LLMProviderFactory(settings)
    vectordb_factory = VectorDBProviderFactory(config=settings, db_client=app.db_client)

    app.generation_client = llm_factory.create(provider=settings.GENERATION_BACKEND)
    app.generation_client.set_generation_model(model_id=settings.GENERATION_MODEL_ID)

    app.embedding_client = llm_factory.create(provider=settings.EMBEDDING_BACKEND)
    app.embedding_client.set_embedding_model(
        model_id=settings.EMBEDDING_MODEL_ID,
        embedding_size=settings.EMBEDDING_MODEL_SIZE,
    )

    app.vectordb_client = vectordb_factory.create(provider=settings.VECTOR_DB_BACKEND)
    await app.vectordb_client.connect()

    app.template_parser = TemplateParser(
        language=settings.PRIMARY_LANG,
        default_language=settings.DEFAULT_LANG,
    )

    logger.info("app.startup", env=settings.ENV, version=settings.APP_VERSION)
    try:
        yield
    finally:
        await app.vectordb_client.disconnect()
        await dispose_engine()
        logger.info("app.shutdown")


def install_security_middleware(app: FastAPI) -> None:
    """Attach the cross-cutting security middleware (security spec §106).

    Extracted from ``create_app`` so the test suite can build an app on the
    same stack the server runs. Security middleware that only exists in
    production is security middleware nobody tests.

    Ordering note: Starlette applies middleware in reverse registration order,
    so the last one added is the outermost. ``BodySizeLimitMiddleware`` is
    added last and therefore sees the request first — it can reject an
    oversized upload before anything else allocates for it (§69).
    """
    settings = get_settings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        # Credentialed requests from any origin is the combination that turns
        # CORS into a vulnerability, so the two are mutually exclusive (§44).
        allow_credentials="*" not in settings.CORS_ORIGINS,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Retry-After"],
        max_age=600,
    )
    if "*" not in settings.TRUSTED_HOSTS:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.TRUSTED_HOSTS)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(BodySizeLimitMiddleware)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan,
        # Interactive docs describe every endpoint and schema in the system.
        # Useful in dev, free reconnaissance in production (§59, §64).
        docs_url=None if settings.is_prod else "/docs",
        redoc_url=None if settings.is_prod else "/redoc",
        openapi_url=None if settings.is_prod else "/openapi.json",
    )

    install_security_middleware(app)
    install_error_handlers(app)
    setup_metrics(app)

    # Legacy routers (retired phase-by-phase).
    from routes import base, data, nlp

    app.include_router(base.base_router)
    app.include_router(data.data_router)
    app.include_router(nlp.nlp_router)

    # New real-estate API routers are registered here as each phase lands.
    try:
        from api.router import api_router

        app.include_router(api_router)
    except ImportError:
        logger.warning("api.router not yet available — legacy routes only")

    return app


app = create_app()
