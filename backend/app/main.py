
from dotenv import load_dotenv

# Load environment variables before importing application routes.
load_dotenv()

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.api.engineer_routes import router as engineer_router
from app.database.connection import engine
from app.models.alarm import Base
from app.models.engineer import Engineer  # Registers the engineer table

from app.database.alarm_repository import AlarmRepository

POLL_INTERVAL_SECONDS = 1.0
BATCH_SIZE = 250


async def poll_staging_loop():
    while True:
        try:
            processed_count = await asyncio.to_thread(
                AlarmRepository.process_staging_batch, BATCH_SIZE
            )
            if processed_count == BATCH_SIZE:
                # If we processed a full batch, immediately check for more
                continue
        except Exception as e:
            print(f"[Staging Poller Error] {e}")
        await asyncio.sleep(POLL_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ensure alarms and alarms_staging table exist at startup
    Base.metadata.create_all(bind=engine)

    # start background poller
    poller_task = asyncio.create_task(poll_staging_loop())
    yield
    # Stop poller on shutdown
    poller_task.cancel()


app = FastAPI(
    title="SCADA Alarm Intelligence API",
    version="1.0.0",
    lifespan=lifespan,
)

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    # Production frontend
    "https://alarm-filter-2gzd.vercel.app",
    # also add DMZ origin here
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
