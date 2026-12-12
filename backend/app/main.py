from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.exceptions import SignalCareError, signalcare_exception_handler, validation_exception_handler
from app.core.logging import configure_logging
from app.core.state import store
from app.api.routes import auth, sessions, slots, events, rules, reports, instructions, speech, emergency
from fastapi.exceptions import RequestValidationError


settings = get_settings()
configure_logging()
logger = logging.getLogger("signalcare")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await store.start()
        logger.info("Database connected: %s", "MongoDB" if store.persistent else "in-memory fallback")
    except Exception as exc:
        logger.error("MongoDB unavailable; using in-memory fallback: %s", type(exc).__name__)
    yield
    await store.stop()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="SignalCare backend API. Patient intake uses structured and confirmed slots only.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_exception_handler(SignalCareError, signalcare_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)

app.include_router(auth.router)
app.include_router(sessions.router)
app.include_router(slots.router)
app.include_router(events.router)
app.include_router(rules.router)
app.include_router(reports.router)
app.include_router(instructions.router)
app.include_router(speech.router)
app.include_router(emergency.router)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "database": "mongodb" if store.persistent else "memory",
        "environment": settings.environment,
        "rules": {
            "version": "0.1-draft",
            "clinicianReviewed": False,
        },
        "disclaimer": "Student prototype; not for real patients.",
    }
