
from dotenv import load_dotenv

# Load environment variables before importing application routes.
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.api.engineer_routes import router as engineer_router
from app.database.connection import engine
from app.models.alarm import Base
from app.models.engineer import Engineer  # Registers the engineer table


app = FastAPI(
    title="SCADA Alarm Intelligence API",
    version="1.0.0",
)

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://alarm-filter-2gzd.vercel.app",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Preserve the existing alarm-processing API.
app.include_router(router)

# Add the protected engineer-administration API.
app.include_router(engineer_router)


@app.on_event("startup")
def initialize_database_tables():
    """Create missing tables without dropping existing database tables."""
    Base.metadata.create_all(bind=engine)


@app.get("/")
async def home():
    return {
        "status": "Running",
        "system": "SCADA Alarm Intelligence Platform",
        "version": "1.0.0",
        "message": "Backend is online.",
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}
