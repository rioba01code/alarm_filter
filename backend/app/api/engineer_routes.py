
import json
import os
import secrets
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, status

from app.database.connection import SessionLocal
from app.database.engineer_repository import EngineerRepository
from app.models.engineer import Engineer
from app.schemas.engineer import (
    EngineerCreate,
    EngineerRead,
    EngineerUpdate,
)

router = APIRouter(
    prefix="/admin/engineers",
    tags=["Engineer Administration"],
)


def require_admin(x_admin_token: str | None) -> None:
    """Validate the shared administrator token."""
    expected_token = os.getenv("NOTIFICATION_ADMIN_TOKEN", "")

    if not expected_token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Administrator access is not configured.",
        )

    if not x_admin_token or not secrets.compare_digest(
        x_admin_token, expected_token
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid administrator token.",
        )


@router.get("", response_model=list[EngineerRead])
def list_engineers(
    x_admin_token: str | None = Header(default=None),
):
    """List all engineers."""
    require_admin(x_admin_token)
    return EngineerRepository.list_all()


@router.get("/{engineer_id}", response_model=EngineerRead)
def get_engineer(
    engineer_id: str,
    x_admin_token: str | None = Header(default=None),
):
    """Retrieve an engineer by ID."""
    require_admin(x_admin_token)

    engineer = EngineerRepository.get(engineer_id)

    if engineer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Engineer not found.",
        )

    return engineer


@router.post(
    "",
    response_model=EngineerRead,
    status_code=status.HTTP_201_CREATED,
)
def create_engineer(
    payload: EngineerCreate,
    x_admin_token: str | None = Header(default=None),
):
    """Create an engineer; new records default to inactive."""
    require_admin(x_admin_token)

    try:
        return EngineerRepository.create(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.patch("/{engineer_id}", response_model=EngineerRead)
def update_engineer(
    engineer_id: str,
    payload: EngineerUpdate,
    x_admin_token: str | None = Header(default=None),
):
    """Update selected engineer fields."""
    require_admin(x_admin_token)

    changes = payload.model_dump(exclude_unset=True)

    try:
        engineer = EngineerRepository.update(engineer_id, changes)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if engineer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Engineer not found.",
        )

    return engineer


@router.post("/import-json")
def import_engineers_from_json(
    x_admin_token: str | None = Header(default=None),
):
    """Import JSON engineers without activating any recipients."""
    require_admin(x_admin_token)

    directory_path = (
        Path(__file__).resolve().parent.parent
        / "data"
        / "engineers.json"
    )

    try:
        with directory_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Engineer directory could not be read.",
        ) from exc

    records = data.get("engineers") if isinstance(data, dict) else None

    if not isinstance(records, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The JSON file must contain an engineers list.",
        )

    # Validate the whole input before starting database changes.
    validated_records = []

    try:
        for record in records:
            if not isinstance(record, dict):
                raise ValueError("Every engineer entry must be an object.")

            payload = EngineerCreate.model_validate(record)
            validated_records.append(payload)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid engineer data in the JSON directory.",
        ) from exc

    imported = 0
    skipped = 0

    with SessionLocal() as db:
        try:
            for payload in validated_records:
                existing_id = db.get(Engineer, payload.id)

                existing_email = (
                    db.query(Engineer)
                    .filter(Engineer.email == payload.email)
                    .first()
                )

                # Never overwrite existing engineer records.
                if existing_id is not None or existing_email is not None:
                    skipped += 1
                    continue

                engineer = Engineer(
                    id=payload.id,
                    name=payload.name,
                    email=payload.email,
                    team=payload.team,
                    stations=payload.stations,
                    active=False,
                )

                db.add(engineer)
                imported += 1

            db.commit()

        except Exception as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Import failed; database changes were rolled back.",
            ) from exc

    return {
        "message": "Engineer import completed.",
        "imported": imported,
        "skipped_existing_records": skipped,
        "all_imported_engineers_inactive": True,
    }
