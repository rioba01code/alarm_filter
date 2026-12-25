
import logging
import os
from datetime import datetime, timezone

from app.services.notifications.email_service import EmailService
from app.services.engineer_router import EngineerRouter


logger = logging.getLogger(__name__)


class NotificationService:
    """Route SCADA notifications with a safe default."""

    LIVE_FLAG = "ENABLE_LIVE_DC_NOTIFICATIONS"

    RESOLVED_STATES = {
        "normal",
        "restored",
        "cleared",
        "reset",
        "acknowledged",
        "healthy",
    }

    ACTIVE_STATES = {
        "operated",
        "tripped",
        "trip",
        "active",
        "alarm",
        "fault",
        "failed",
        "failure",
        "open",
    }

    @staticmethod
    def send_email_notification(
        recipient: str,
        subject: str,
        body: str,
    ) -> dict:
        """Send a manually requested email through the email service."""
        return EmailService.send_email(
            recipient=recipient,
            subject=subject,
            body=body,
        )

    @staticmethod
    def _audit(status: str, reason: str, alarm: dict) -> None:
        """Write a minimal audit event without exposing recipient addresses."""
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": status,
            "reason": reason,
            "station": str(
                alarm.get("Station") or alarm.get("Substation") or ""
            ).strip() or None,
            "priority": str(alarm.get("Priority") or "").strip() or None,
            "category": str(alarm.get("Category") or "").strip() or None,
            "alarm": str(alarm.get("Alarm") or "").strip() or None,
        }
        logger.info("SCADA_NOTIFICATION_AUDIT %s", event)

    @staticmethod
    def _safe_engineer_details(engineers: list) -> list:
        """Return routing identities without exposing email addresses."""
        return [
            {
                "engineer_id": engineer.get("id"),
                "name": engineer.get("name"),
                "team": engineer.get("team"),
            }
            for engineer in engineers
        ]

    @classmethod
    def route_alarm_notification(
        cls,
        alarm: dict,
        dry_run: bool = True,
    ) -> dict:
        """Route approved Critical DC alarms; never send by default."""

        team = str(alarm.get("Assigned Team") or "").strip()
        priority = str(alarm.get("Priority") or "").strip()
        category = str(alarm.get("Category") or "").strip()
        description = str(alarm.get("Alarm") or "").strip()
        station = str(
            alarm.get("Station") or alarm.get("Substation") or ""
        ).strip()

        event_state = str(alarm.get("EventState") or "").strip().casefold()
        status = str(alarm.get("Status") or "").strip().casefold()

        def blocked(reason: str, success: bool = False) -> dict:
            cls._audit("blocked", reason, alarm)
            return {
                "success": success,
                "status": "blocked",
                "reason": reason,
                "routed_count": 0,
                "sent_count": 0,
                "matched_engineers": [],
            }

        # Dry-run must never send, regardless of configuration.
        if dry_run:
            if not team:
                return blocked("missing_team")
            if not station:
                return blocked("missing_station")

            try:
                engineers = EngineerRouter.route(team=team, station=station)
            except (RuntimeError, OSError, ValueError):
                logger.exception("Engineer routing failed during dry-run")
                cls._audit("error", "engineer_directory_error", alarm)
                return {
                    "success": False,
                    "status": "routing_error",
                    "routed_count": 0,
                    "sent_count": 0,
                    "matched_engineers": [],
                }

            matched_engineers = cls._safe_engineer_details(engineers)

            cls._audit("dry_run", "no_email_sent", alarm)
            return {
                "success": True,
                "status": "dry_run",
                "team": team,
                "priority": priority,
                "routed_count": len(engineers),
                "sent_count": 0,
                "matched_engineers": matched_engineers,
            }

        # Explicit opt-in is required for live delivery.
        if os.getenv(cls.LIVE_FLAG, "").strip().casefold() != "true":
            return blocked("live_notifications_disabled")

        # Only Critical DC System alarms may be sent automatically.
        if category.casefold() != "dc system":
            return blocked("category_not_approved")

        if priority.casefold() != "critical":
            return blocked("priority_not_approved")

        if not team:
            return blocked("missing_team")

        if not station:
            return blocked("missing_station")

        if not description:
            return blocked("missing_alarm_description")

        # Never send notifications for resolved or healthy conditions.
        if status in cls.RESOLVED_STATES:
            return blocked("resolved_status")

        if event_state in cls.RESOLVED_STATES:
            return blocked("resolved_event_state")

        # Require an explicit active state; ambiguous states fail closed.
        if event_state not in cls.ACTIVE_STATES:
            return blocked("event_state_not_confirmed_active")

        try:
            engineers = EngineerRouter.route(team=team, station=station)
        except (RuntimeError, OSError, ValueError):
            logger.exception("Engineer routing failed")
            cls._audit("error", "engineer_directory_error", alarm)
            return {
                "success": False,
                "status": "routing_error",
                "routed_count": 0,
                "sent_count": 0,
            }

        if not engineers:
            return blocked("no_eligible_station_engineers", success=True)

        subject = (
            f"[SCADA CRITICAL] {station} - DC System alarm"
        )
        body = (
            "SCADA Alarm Intelligence Platform\n\n"
            "Priority: Critical\n"
            "Category: DC System\n"
            f"Assigned team: {team}\n"
            f"Station: {station}\n"
            f"Event state: {event_state}\n\n"
            f"Alarm description:\n{description}\n\n"
            "Please assess this advisory notification using your "
            "authorised operational procedures. This system does not "
            "issue SCADA control commands."
        )

        results = []
        for engineer in engineers:
            result = EmailService.send_email(
                recipient=engineer["email"],
                subject=subject,
                body=body,
            )
            sent = bool(result.get("success"))
            results.append({
                "engineer_id": engineer.get("id"),
                "success": sent,
                "status": result.get("status", "unknown"),
            })
            cls._audit(
                "smtp_accepted" if sent else "send_failed",
                str(result.get("status", "unknown")),
                alarm,
            )

        sent_count = sum(item["success"] for item in results)
        all_sent = sent_count == len(results)

        return {
            "success": all_sent,
            "status": (
                "sent" if all_sent
                else "partially_sent" if sent_count
                else "failed"
            ),
            "team": team,
            "routed_count": len(engineers),
            "sent_count": sent_count,
            "results": results,
        }
