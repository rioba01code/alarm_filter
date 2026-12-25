
from sqlalchemy.exc import IntegrityError

from app.database.connection import SessionLocal
from app.models.engineer import Engineer


class EngineerRepository:
    """Database operations for administrator-managed engineers."""

    @staticmethod
    def list_all() -> list[Engineer]:
        with SessionLocal() as db:
            return (
                db.query(Engineer)
                .order_by(Engineer.name.asc())
                .all()
            )

    @staticmethod
    def get(engineer_id: str) -> Engineer | None:
        with SessionLocal() as db:
            return db.get(Engineer, engineer_id)

    @staticmethod
    def create(data: dict) -> Engineer:
        with SessionLocal() as db:
            engineer = Engineer(**data)
            db.add(engineer)

            try:
                db.commit()
                db.refresh(engineer)
                db.expunge(engineer)
                return engineer
            except IntegrityError as exc:
                db.rollback()
                raise ValueError(
                    "An engineer with this ID or email already exists."
                ) from exc

    @staticmethod
    def update(engineer_id: str, changes: dict) -> Engineer | None:
        with SessionLocal() as db:
            engineer = db.get(Engineer, engineer_id)

            if engineer is None:
                return None

            for field, value in changes.items():
                setattr(engineer, field, value)

            try:
                db.commit()
                db.refresh(engineer)
                db.expunge(engineer)
                return engineer
            except IntegrityError as exc:
                db.rollback()
                raise ValueError(
                    "An engineer with this email already exists."
                ) from exc
