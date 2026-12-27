import os
import secrets
import math
from uuid import uuid4
from collections.abc import Mapping
from numbers import Real
import asyncio
import pandas as pd
from app.database.connection import SessionLocal
from app.models.alarm import Alarm

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Header,
    HTTPException,
    Body,
    Query,
)

from app.services.historian.historian_loader import HistorianLoader
from app.services.alarm_processor import AlarmProcessor
from app.services.notification_service import NotificationService
from app.database.engineer_repository import EngineerRepository
from app.services.dashboard_cache import get_cached_dashboard, set_cached_dashboard

router = APIRouter()
processor = AlarmProcessor()


# ---------------------------------------------------------
# ADMIN AUTHENTICATION
# ---------------------------------------------------------


def require_admin(x_admin_token: str) -> None:
    """Validate the administrator token used by protected endpoints."""

    expected_token = os.getenv("NOTIFICATION_ADMIN_TOKEN", "")

    if not expected_token:
        raise HTTPException(
            status_code=503,
            detail="Administrator access is not configured.",
        )

    if not secrets.compare_digest(x_admin_token, expected_token):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized.",
        )


# ---------------------------------------------------------
# ENGINEER VALIDATION AND SERIALIZATION
# ---------------------------------------------------------


def serialize_engineer(engineer):
    return {
        "id": engineer.id,
        "name": engineer.name,
        "email": engineer.email,
        "team": engineer.team,
        "stations": engineer.stations or [],
        "active": engineer.active,
    }


def validate_email(email):
    if not isinstance(email, str):
        raise HTTPException(
            status_code=422,
            detail="Email must be a string.",
        )

    email = email.strip().lower()

    if (
        not email
        or len(email) > 254
        or email.count("@") != 1
        or any(char.isspace() for char in email)
        or "." not in email.rsplit("@", 1)[1]
    ):
        raise HTTPException(
            status_code=422,
            detail="Enter a valid email address.",
        )

    return email


def validate_stations(stations):
    if not isinstance(stations, list):
        raise HTTPException(
            status_code=422,
            detail="Stations must be supplied as a list.",
        )

    cleaned = []

    for station in stations:
        if not isinstance(station, str) or not station.strip():
            raise HTTPException(
                status_code=422,
                detail="Every station must be a non-empty string.",
            )

        station = station.strip()

        if station.casefold() not in {item.casefold() for item in cleaned}:
            cleaned.append(station)

    return cleaned


def validate_engineer_fields(data, allowed_fields):
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=422,
            detail="Request body must be a JSON object.",
        )

    unknown = set(data) - set(allowed_fields)

    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported fields: {', '.join(sorted(unknown))}",
        )

    cleaned = {}

    for field in ("name", "team"):
        if field in data:
            value = data[field]

            if not isinstance(value, str) or not value.strip():
                raise HTTPException(
                    status_code=422,
                    detail=f"{field} must be a non-empty string.",
                )

            cleaned[field] = value.strip()

    if "email" in data:
        cleaned["email"] = validate_email(data["email"])

    if "stations" in data:
        cleaned["stations"] = validate_stations(data["stations"])

    return cleaned


# ---------------------------------------------------------
# JSON-SAFE DASHBOARD CONVERSION
# ---------------------------------------------------------


def make_json_safe(value):
    """
    Recursively convert dashboard data into JSON-compatible values.
    """

    if isinstance(value, Mapping):
        return {str(key): make_json_safe(item) for key, item in value.items()}

    if isinstance(value, (list, tuple)):
        return [make_json_safe(item) for item in value]

    if hasattr(value, "item") and callable(value.item):
        try:
            value = value.item()
        except (ValueError, TypeError):
            pass

    if isinstance(value, Real) and not isinstance(value, bool):
        if not math.isfinite(value):
            return None

    return value


# ---------------------------------------------------------
# ADMIN ENGINEER MANAGEMENT
# ---------------------------------------------------------


@router.get("/admin/engineers")
async def list_engineers(
    x_admin_token: str = Header(
        default="",
        alias="X-Admin-Token",
    ),
):
    """List all registered engineers."""

    require_admin(x_admin_token)

    engineers = EngineerRepository.list_all()

    return {
        "success": True,
        "count": len(engineers),
        "engineers": [serialize_engineer(engineer) for engineer in engineers],
    }


@router.get("/admin/engineers/{engineer_id}")
async def get_engineer(
    engineer_id: str,
    x_admin_token: str = Header(
        default="",
        alias="X-Admin-Token",
    ),
):
    """Retrieve one engineer."""

    require_admin(x_admin_token)

    engineer = EngineerRepository.get(engineer_id)

    if engineer is None:
        raise HTTPException(
            status_code=404,
            detail="Engineer not found.",
        )

    return {
        "success": True,
        "engineer": serialize_engineer(engineer),
    }


@router.post("/admin/engineers", status_code=201)
async def create_engineer(
    data: dict = Body(...),
    x_admin_token: str = Header(
        default="",
        alias="X-Admin-Token",
    ),
):
    """
    Register an engineer.

    New engineers are always inactive until an administrator
    explicitly activates them.
    """

    require_admin(x_admin_token)

    cleaned = validate_engineer_fields(
        data,
        {"name", "email", "team", "stations"},
    )

    required = {"name", "email", "team"}
    missing = required - set(cleaned)

    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Missing required fields: {', '.join(sorted(missing))}",
        )

    engineer_data = {
        "id": str(uuid4()),
        "name": cleaned["name"],
        "email": cleaned["email"],
        "team": cleaned["team"],
        "stations": cleaned.get("stations", []),
        "active": False,
    }

    try:
        engineer = EngineerRepository.create(engineer_data)
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return {
        "success": True,
        "message": "Engineer registered successfully. Account is inactive.",
        "engineer": serialize_engineer(engineer),
    }


@router.put("/admin/engineers/{engineer_id}")
async def update_engineer(
    engineer_id: str,
    data: dict = Body(...),
    x_admin_token: str = Header(
        default="",
        alias="X-Admin-Token",
    ),
):
    """Update an engineer's name, email, team or station coverage."""

    require_admin(x_admin_token)

    cleaned = validate_engineer_fields(
        data,
        {"name", "email", "team", "stations"},
    )

    if not cleaned:
        raise HTTPException(
            status_code=422,
            detail="Provide at least one field to update.",
        )

    try:
        engineer = EngineerRepository.update(
            engineer_id,
            cleaned,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    if engineer is None:
        raise HTTPException(
            status_code=404,
            detail="Engineer not found.",
        )

    return {
        "success": True,
        "message": "Engineer details updated successfully.",
        "engineer": serialize_engineer(engineer),
    }


@router.patch("/admin/engineers/{engineer_id}/status")
async def update_engineer_status(
    engineer_id: str,
    data: dict = Body(...),
    x_admin_token: str = Header(
        default="",
        alias="X-Admin-Token",
    ),
):
    """Activate or deactivate an engineer."""

    require_admin(x_admin_token)

    if (
        not isinstance(data, dict)
        or set(data) != {"active"}
        or not isinstance(data["active"], bool)
    ):
        raise HTTPException(
            status_code=422,
            detail='Supply exactly {"active": true} or {"active": false}.',
        )

    engineer = EngineerRepository.update(
        engineer_id,
        {"active": data["active"]},
    )

    if engineer is None:
        raise HTTPException(
            status_code=404,
            detail="Engineer not found.",
        )

    return {
        "success": True,
        "message": (
            "Engineer activated." if engineer.active else "Engineer deactivated."
        ),
        "engineer": serialize_engineer(engineer),
    }


# ---------------------------------------------------------
# SCADA ALARM UPLOAD
# ---------------------------------------------------------


@router.post("/alarms/upload")
async def upload_alarm(
    file: UploadFile = File(...),
    include_alarms: bool = Query(
        default=True,
        description="Include all processed alarm records in the response.",
    ),
    include_details: bool = Query(
        default=True,
        description=(
            "Include detailed alarmTable and correlation records. "
            "Set false for lightweight dashboard responses."
        ),
    ),
):
    """Upload and process a SCADA alarm or SOE file."""

    filename = file.filename or "upload"

    try:
        contents = await file.read()

        if not contents:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty.",
            )

        try:
            df = HistorianLoader.load(filename, contents)
            dashboard = processor.process(df)

        except HTTPException:
            raise

        except Exception:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file could not be processed.",
            )

        response_dashboard = dict(dashboard)

        if not include_alarms:
            response_dashboard.pop("alarms", None)

        if not include_details:
            response_dashboard.pop("alarmTable", None)
            response_dashboard.pop("correlations", None)

        safe_dashboard = make_json_safe(response_dashboard)

        return {
            "success": True,
            "filename": filename,
            "dashboard": safe_dashboard,
        }

    finally:
        await file.close()


# ---------------------------------------------------------
# LATEST PROCESSED SCADA ALARMS (LIVE DB)
# ---------------------------------------------------------


def _build_latest_dashboard(limit: int = 1000):
    """Fetch recent alarms from PostgreSQL and run the analytics pipeline."""
    db = SessionLocal()
    try:
        rows = db.query(Alarm).order_by(Alarm.id.desc()).limit(limit).all()
    finally:
        db.close()

    if not rows:
        return None

    # Reverse to chronological order for trend & flood detection
    rows.reverse()

    df = pd.DataFrame(
        [
            {
                "Timestamp": row.timestamp or "",
                "info": row.info or "",
                "Station": row.station or "",
                "Feeder": row.feeder or "",
                "Device": row.device or "",
                "Alarm": row.alarm or "",
                "Severity": row.severity or "",
                "Priority": row.priority or "",
                "Category": row.category or "",
                "Assigned Team": row.assigned_team or "",
                "Status": row.status or "Open",
            }
            for row in rows
        ]
    )

    return processor.process(df)


# async def get_latest_alarms(
#     limit: int = Query(
#         default=1000,
#         ge=1,
#         le=10000,
#         description="Maximum number of recent alarm records to process.",
#     ),
#     include_alarms: bool = Query(
#         default=True,
#         description="Include all processed alarm records in the response.",
#     ),
#     include_details: bool = Query(
#         default=True,
#         description="Include detailed alarmTable and correlation records.",
#     ),
# ):
#     """Retrieve and analyze the latest SCADA alarms ingested into PostgreSQL."""
#     try:
#         dashboard = await asyncio.to_thread(_build_latest_dashboard, limit)
#     except Exception as exc:
#         raise HTTPException(
#             status_code=500,
#             detail=f"Failed to build dashboard from database: {exc}",
#         ) from exc

#     if dashboard is None:
#         return {
#             "success": False,
#             "dashboard": None,
#             "message": "No alarm records found in database.",
#         }

#     response_dashboard = dict(dashboard)

#     if not include_alarms:
#         response_dashboard.pop("alarms", None)

#     if not include_details:
#         response_dashboard.pop("alarmTable", None)
#         response_dashboard.pop("correlations", None)

#     return {
#         "success": True,
#         "dashboard": make_json_safe(response_dashboard),
#     }


@router.get("/alarms/latest")
async def get_latest_alarms(
    client_version: int = Query(
        default=-1,
        description="Pass the last received version to skip unchanged payloads.",
    ),
    include_alarms: bool = Query(default=True),
    include_details: bool = Query(default=True),
):
    """Serve pre-computed dashboard results from memory without re-running analytics."""
    cached, version = get_cached_dashboard()

    # Fallback on cold start before background worker finishes warming up
    if cached is None:
        raw_dash = await asyncio.to_thread(_build_latest_dashboard, 1000)
        if raw_dash is None:
            return {"success": False, "dashboard": None, "version": 0}
        cached = make_json_safe(raw_dash)
        set_cached_dashboard(cached)
        _, version = get_cached_dashboard()

    # If frontend already has this exact version, return a tiny 40-byte response
    if client_version == version:
        return {"success": True, "unchanged": True, "version": version}

    response_dashboard = dict(cached)

    if not include_alarms:
        response_dashboard.pop("alarms", None)

    if not include_details:
        response_dashboard.pop("alarmTable", None)
        response_dashboard.pop("correlations", None)

    return {
        "success": True,
        "unchanged": False,
        "version": version,
        "dashboard": response_dashboard,
    }


# ---------------------------------------------------------
# ADMIN TEST EMAIL
# ---------------------------------------------------------


@router.post("/notifications/test-email")
async def test_email_notification(
    recipient: str = Body(..., embed=True),
    x_admin_token: str = Header(
        default="",
        alias="X-Admin-Token",
    ),
):
    """Send a test email to a specified recipient."""

    require_admin(x_admin_token)

    recipient = validate_email(recipient)

    result = NotificationService.send_email_notification(
        recipient=recipient,
        subject="SCADA Alarm Intelligence Platform - Email Test",
        body=(
            "This is a test notification from the "
            "SCADA Alarm Intelligence Platform.\n\n"
            "No SCADA alarm is being reported. "
            "This message verifies the configured email channel."
        ),
    )

    if not result.get("success"):
        raise HTTPException(
            status_code=502,
            detail={
                "status": result.get("status", "failed"),
                "message": result.get(
                    "message",
                    "Email delivery failed.",
                ),
            },
        )

    return {
        "success": True,
        "recipient": recipient,
        "status": result.get("status", "sent"),
        "message": "Test email accepted by the SMTP server.",
    }
