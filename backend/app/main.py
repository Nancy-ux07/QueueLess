
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.app.database import engine, Base

# Import models so SQLAlchemy knows all registered tables
from backend.app.models.patient import Patient
from backend.app.models.token import Token
from backend.app.models.queue_control import QueueControl

from backend.app.routes.patients import router as patient_router
from backend.app.routes.tokens import router as token_router
from backend.app.routes.queue import router as queue_router
from backend.app.routes.websocket import router as websocket_router
from backend.app.models.user import User
from backend.app.routes.auth import router as auth_router
APP_ENV = os.getenv("APP_ENV", "development").lower()


@asynccontextmanager
async def lifespan(app: FastAPI):

    try:
        # Verify database connection during startup
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        # Create missing tables
        Base.metadata.create_all(bind=engine)

        print("QueueLess database connected successfully.")

    except SQLAlchemyError as error:
        print("Database startup failed.")
        raise RuntimeError(
            "Unable to connect to the application database."
        ) from error

    yield

    # Dispose database connection pool during shutdown
    engine.dispose()
    print("QueueLess application shut down.")


app = FastAPI(
    title="QueueLess API",
    description="Smart Clinic Queue Management System",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if APP_ENV != "production" else None,
    redoc_url="/redoc" if APP_ENV != "production" else None,
    openapi_url="/openapi.json" if APP_ENV != "production" else None
)


@app.get("/")
def home():
    return {
        "message": "Welcome to QueueLess",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


app.include_router(patient_router)
app.include_router(token_router)
app.include_router(queue_router)
app.include_router(websocket_router)
app.include_router(auth_router)