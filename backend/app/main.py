from dotenv import load_dotenv

# Load environment variables before importing application routes.
load_dotenv()

import asyncio
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import psycopg

from app.api.routes import router, _build_latest_dashboard, make_json_safe
from app.api.engineer_routes import router as engineer_router
from app.database.connection import engine
from app.models.alarm import Base
from app.models.engineer import Engineer  # Registers the engineer table

from app.database.alarm_repository import AlarmRepository
from app.services.historian.historian_loader import HistorianLoader
from app.services.historian.postgresql_loader import PostgreSQLLoader
from app.services.dashboard_cache import set_cached_dashboard

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://alarm_filter_user:postgres_pass@db:5432/alarm_filter",
)

POLL_INTERVAL_SECONDS = 1.0
BATCH_SIZE = 250
DEBOUNCE_SECONDS = 0.25  # groups rapid ODBC inserts into a single batch
batch_event = asyncio.Event()


async def staging_worker_loop():
    """
    waits for Postgresql NOTIFY signals
    and drains pending stage batches and refreshes cache once
    """
    # Warm the cache once at startup if historical alarms already exist
    try:
        initial_dash = await asyncio.to_thread(_build_latest_dashboard, 1000)
        if initial_dash is not None:
            set_cached_dashboard(make_json_safe(initial_dash))
    except Exception as e:
        print(f"[Cache Warmup Error] {e}")
    while True:
        await batch_event.wait()
        # wait for burst inserts to settle before querying
        await asyncio.sleep(DEBOUNCE_SECONDS)
        batch_event.clear()

        try:
            while True:
                processed_count = await asyncio.to_thread(
                    AlarmRepository.process_staging_batch, BATCH_SIZE
                )
                if processed_count > 0:
                    print(f"[Staging Worker] Processed {processed_count} alarm(s).")

                # keep draining immediately if a full batch was processed
                if processed_count < BATCH_SIZE:
                    break
        except Exception as e:
            print(f"[Staging Worker Error] {e}")


async def listen_to_progress():
    """
    Maintain persistent Listen connection for new alarm channel.
    """
    dsn = DATABASE_URL.replace("postgresql+psycopg://", "postgresql://")

    while True:
        try:
            async with await psycopg.AsyncConnection.connect(
                dsn, autocommit=True
            ) as conn:
                await conn.execute("LISTEN new_alarm_channel;")
                # trigger once on connect/reconnect o drain any rows inserted while offline
                batch_event.set()
                print("[PG listener] Listening on new_alarm_channel...")

                async for _notify in conn.notifies():
                    batch_event.set()
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"[PG Listener] Connection dropped, retrying in 3s: {e}")
            await asyncio.sleep(3)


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

    # start background tasks
    worker_task = asyncio.create_task(staging_worker_loop())
    listener_task = asyncio.create_task(listen_to_progress())
    poller_task = asyncio.create_task(poll_staging_loop())
    yield

    # Stop tasks on shutdown
    poller_task.cancel()
    listener_task.cancel()
    worker_task.cancel()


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
