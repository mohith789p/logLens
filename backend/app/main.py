from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.middleware.request_id import request_context_middleware
from app.api.router import api_router
from app.core import config
from app.core.logging import configure_logging
from app.database import session as db_session


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    config.validate_jwt_secret(config.settings.jwt_secret, config.settings.jwt_algorithm)
    db_session.Base.metadata.create_all(bind=db_session.engine)
    yield


configure_logging()
app = FastAPI(title="LogLens API", version="0.1.0", lifespan=lifespan)

app.middleware("http")(request_context_middleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(config.settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
