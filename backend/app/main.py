from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, emergency, events, instructions, notes, reports, rules, sessions, slots, speech
from app.core.config import get_settings
from app.core.exceptions import SignalCareError, signalcare_exception_handler, validation_exception_handler
from app.core.logging import configure_logging
from app.core.rate_limit import RateLimitMiddleware
from app.core.state import store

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

app.add_middleware(RateLimitMiddleware)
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
app.include_router(notes.router)
app.include_router(speech.router)
app.include_router(emergency.router)


@app.get("/health")
async def health():
    mongo_alive = await store.ping() if store.persistent else False
    return {
        "status": "ok",
        "database": "mongodb" if mongo_alive else "memory",
        "environment": settings.environment,
        "rules": {
            "version": "0.1-draft",
            "clinicianReviewed": False,
        },
        "disclaimer": "Student prototype; not for real patients.",
    }
