from sqlalchemy.orm import declarative_base
from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import Index, text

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
        ),
    )
