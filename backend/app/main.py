"""ClueCraft FastAPI application. Run from the project root:
    uvicorn backend.app.main:app --reload
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from .config import settings
from .database import Base, SessionLocal, engine, ensure_database_exists
from .gemini import GeminiError
from .routers import router
from .seed import seed_if_empty

log = logging.getLogger("cluecraft")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="ClueCraft API", version="1.0.0",
              description="Building understanding one clue at a time.")
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def startup():
    try:
        ensure_database_exists()
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            seed_if_empty(db)
        finally:
            db.close()
        log.info("Database ready.")
    except Exception as e:  # keep the server up so /api/health can explain the problem
        log.error("Database initialisation failed: %s", e)
    if not settings.GEMINI_API_KEY:
        log.warning("GEMINI_API_KEY is not set - AI features will return 503 until it is added to .env")


@app.exception_handler(GeminiError)
async def gemini_error_handler(request: Request, exc: GeminiError):
    log.warning("Gemini error [%s]: %s", exc.code, exc.message)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message, "error_code": exc.code})


@app.exception_handler(SQLAlchemyError)
async def db_error_handler(request: Request, exc: SQLAlchemyError):
    log.error("Database error: %s", exc)
    return JSONResponse(status_code=503, content={"detail": "Database error. Is MySQL running in XAMPP?", "error_code": "database_error"})


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "Invalid request. Check the code length and required fields.", "error_code": "validation_error"})


app.include_router(router)

if settings.FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(settings.FRONTEND_DIR), html=True), name="frontend")
