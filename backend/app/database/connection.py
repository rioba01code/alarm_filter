import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# from sqlalchemy.engine import Engine

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://alarm_filter_user:postgres_pass@db:5432/alarm_filter",
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
