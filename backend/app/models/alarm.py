from sqlalchemy.orm import declarative_base
from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import Index, text, DateTime, Boolean, DDL, event
from sqlalchemy.sql import func

Base = declarative_base()


class Alarm(Base):

    __tablename__ = "alarms"

    id = Column(Integer, primary_key=True, index=True)
    staging_id = Column(Integer, unique=True, nullable=True)
    info = Column(String)

    timestamp = Column(String)

    station = Column(String)

    feeder = Column(String)

    device = Column(String)

    alarm = Column(String)

    severity = Column(String)

    priority = Column(String)

    category = Column(String)

    assigned_team = Column(String)

    status = Column(String)


class AlarmStaging(Base):
    __tablename__ = "alarm_staging"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(String)
    info = Column(String)
    # station = Column(String)
    # feeder = Column(String)
    # device = Column(String)
    # alarm = Column(String)
    # severity = Column(String)
    # priority = Column(String)
    # category = Column(String)
    # assigned_team = Column(String)
    # status = Column(String)

    # poller state: 0 for pending, 1 for processed, 2 for failed or filtered
    processed = Column(Integer, default=0, server_default=text("0"), nullable=False)

    # partial index to keep odbc inserts fast, poller queries instant
    __table_args__ = (
        Index(
            "idx_alarm_staging_unprocessed",
            "id",
            sqlite_where=(processed == 0),
            postgresql_where=(processed == 0),
        ),
    )


# Trigger function & trigger attached automatically on table creation in postgresql
notify_alarm_ddl = DDL("""
CREATE OR REPLACE FUNCTION notify_new_alarm()
RETURNS trigger AS $$
BEGIN
    IF NEW.processed = 0 THEN
        PERFORM pg_notify('new_alarm_channel', NEW.id::text);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS alarm_staging_insert_trigger ON alarm_staging;

CREATE TRIGGER alarm_staging_insert_trigger
AFTER INSERT ON alarm_staging
FOR EACH ROW
EXECUTE FUNCTION notify_new_alarm();
""")

event.listen(
    AlarmStaging.__table__,
    "after_create",
    notify_alarm_ddl.execute_if(dialect="postgresql"),
)
