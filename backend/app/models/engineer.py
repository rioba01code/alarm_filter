from sqlalchemy import Boolean, Column, JSON, String

from app.models.alarm import Base


class Engineer(Base):
    """An administrator-managed engineer and their routing coverage."""

    __tablename__ = "engineers"

    id = Column(String(64), primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    email = Column(String(254), nullable=False, unique=True, index=True)
    team = Column(String(100), nullable=False, index=True)
    stations = Column(JSON, nullable=False, default=list)
    active = Column(Boolean, nullable=False, default=False)