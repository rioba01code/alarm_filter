from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.engine import Engine

DATABASE_URL = "sqlite:///app/database/alarm_filter.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30},
)


# runs every time SQLalchemy opens a new SQlite connection, sets journal mode to WAL and busy timeout to 10 seconds
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA synchronous=NORMAL;")
    cursor.execute("PRAGMA busy_timeout=10000")  # 10 secs before lock error
    cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
