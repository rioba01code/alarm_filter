import pandas as pd

from app.services.alarm_processor import AlarmProcessor
from app.services.engineer_router import EngineerRouter
from app.services.notification_service import NotificationService


def test_inactive_engineers_are_not_routed():
    """Inactive engineers must never be selected as recipients."""

    recipients = EngineerRouter.route(
        team="SCADA Team",
        station="Machakos SS",
    )

    assert recipients == []


def test_unknown_team_returns_no_recipients():
    recipients = EngineerRouter.route(
        team="Unknown Team",
        station="Machakos SS",
    )

    assert recipients == []


def test_blank_team_returns_no_recipients():
    recipients = EngineerRouter.route(
        team="",
        station="Machakos SS",
    )

    assert recipients == []


def test_dry_run_never_sends_email():
    """A dry-run must never send an email."""

    alarm = {
        "Assigned Team": "SCADA Team",
        "Priority": "Critical",
        "Category": "DC System",
        "Alarm": "Battery charger failure - test event",
        "Station": "Machakos SS",
        "EventState": "active",
        "Status": "Open",
    }

    result = NotificationService.route_alarm_notification(
        alarm=alarm,
        dry_run=True,
    )

    assert result["success"] is True
    assert result["status"] == "dry_run"
    assert result["sent_count"] == 0
    assert result["routed_count"] == 0


def test_stage_13_keeps_notifications_in_dry_run():
    """Stage 13 checks routes without sending operational emails."""

    df = pd.DataFrame([
        {
            "Priority": "Critical",
            "Assigned Team": "SCADA Team",
            "Category": "DC System",
            "Alarm": "Battery charger failure - test",
            "Station": "Machakos SS",
            "EventState": "active",
            "Status": "Open",
        },
        {
            "Priority": "Major",
            "Assigned Team": "Transformer Maintenance",
            "Category": "Transformer",
            "Alarm": "Transformer temperature alarm - test",
            "Station": "Machakos SS",
            "EventState": "active",
            "Status": "Open",
        },
        {
            "Priority": "Minor",
            "Assigned Team": "Operations",
            "Category": "Operations",
            "Alarm": "Minor alarm - test",
            "Station": "Machakos SS",
            "EventState": "active",
            "Status": "Open",
        },
    ])

    result = AlarmProcessor.build_notification_routing_summary(df)

    assert result["mode"] == "dry_run"
    assert result["alarms_checked"] == 2
    assert result["notifications_sent"] == 0
    assert result["alarms_without_recipients"] == 2
    assert result["eligible_routes"] == 0
    assert result["routing_errors"] == 0