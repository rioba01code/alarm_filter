
import math
import time

from app.services.engines.data_validator import DataValidator
from app.services.engines.duplicate_filter import DuplicateFilter
from app.services.engines.priority_engine import PriorityEngine
from app.services.engines.category_engine import CategoryEngine
from app.services.engines.assignment_engine import AssignmentEngine
from app.services.engines.correlation_engine import CorrelationEngine
from app.services.engines.flood_detector import FloodDetector
from app.services.engines.incident_engine import IncidentEngine
from app.services.engines.suppression_engine import SuppressionEngine
from app.services.engines.nuisance_detector import NuisanceDetector
from app.services.engines.recommendation_engine import RecommendationEngine

from app.services.report_generator import ReportGenerator
from app.services.notification_service import NotificationService


class AlarmProcessor:
    """
    Main SCADA alarm-processing pipeline.

    Stage 1: Validate alarm data.
    Stage 2: Remove duplicate alarms.
    Stage 3: Suppress secondary alarms.
    Stage 4: Classify alarm priority.
    Stage 5: Categorise alarms.
    Stage 6: Assign response teams.
    Stage 7: Detect correlated alarms.
    Stage 8: Detect alarm floods.
    Stage 9: Generate incidents.
    Stage 10: Detect nuisance alarms.
    Stage 11: Generate recommendations.
    Stage 12: Generate dashboard report.
    Stage 13: Check engineer notification routes.

    Operational notifications remain in dry-run mode.
    This processor never sends operational emails automatically.
    """

    NOTIFICATION_PRIORITIES = {"critical", "major"}

    # ==========================================================
    # LOGGING
    # ==========================================================

    @staticmethod
    def log(step, message):
        print(f"[{step}/13] {message}", flush=True)

    # ==========================================================
    # TIMER
    # ==========================================================

    @staticmethod
    def timer(name, start):
        elapsed = time.perf_counter() - start
        print(f"{name:<30} {elapsed:.3f} sec", flush=True)
        return elapsed

    # ==========================================================
    # SAFE VALUE CONVERSION
    # ==========================================================

    @staticmethod
    def _text(value):
        """Convert a value to stripped text without treating NaN as text."""
        if value is None:
            return ""

        try:
            if math.isnan(value):
                return ""
        except (TypeError, ValueError):
            pass

        text = str(value).strip()

        if text.casefold() in {"nan", "none", "null", "<na>"}:
            return ""

        return text

    # ==========================================================
    # ENGINEER NOTIFICATION ROUTING — DRY RUN ONLY
    # ==========================================================

    @classmethod
    def build_notification_routing_summary(cls, df):
        """
        Check Critical and Major alarms against the engineer directory.

        Records safe engineer identities in a per-alarm routing audit.
        Email addresses are deliberately excluded.

        This method only checks routing eligibility. It does not send
        operational emails. NotificationService is explicitly called
        with dry_run=True for every eligible alarm.
        """

        summary = {
            "mode": "dry_run",
            "alarms_checked": 0,
            "alarms_with_recipients": 0,
            "alarms_without_recipients": 0,
            "eligible_routes": 0,
            "notifications_sent": 0,
            "routing_errors": 0,
            "priority_column_found": "Priority" in df.columns,
            "priority_values_seen": {},
            "skip_reasons": {},
            "routing_audit": [],
        }

        if df.empty:
            print(
                "[ROUTING DEBUG] No rows were supplied to the "
                "notification routing summary.",
                flush=True,
            )
            return summary

        if "Priority" not in df.columns:
            print(
                "[ROUTING DEBUG] Priority column is missing. "
                f"Available columns: {df.columns.tolist()}",
                flush=True,
            )
            summary["skip_reasons"]["missing_priority_column"] = len(df)
            return summary

        # Record the actual priority values reaching Stage 13.
        raw_priorities = df["Priority"].map(cls._text)

        summary["priority_values_seen"] = {
            str(key): int(value)
            for key, value in raw_priorities.value_counts(
                dropna=False
            ).items()
        }

        print(
            "[ROUTING DEBUG] Priority values reaching Stage 13: "
            f"{summary['priority_values_seen']}",
            flush=True,
        )

        for _, row in df.iterrows():
            priority_text = cls._text(row.get("Priority"))
            priority_key = priority_text.casefold()

            # Only Critical and Major alarms are eligible for checks.
            if priority_key not in cls.NOTIFICATION_PRIORITIES:
                reason = priority_text or "missing_priority"

                summary["skip_reasons"][reason] = (
                    summary["skip_reasons"].get(reason, 0) + 1
                )
                continue

            summary["alarms_checked"] += 1

            # Build an audit record for this individual alarm.
            audit_entry = {
                "station": cls._text(
                    row.get("Station") or row.get("Substation")
                ) or None,
                "priority": priority_text or None,
                "category": cls._text(row.get("Category")) or None,
                "alarm": cls._text(row.get("Alarm")) or None,
                "assigned_team": cls._text(
                    row.get("Assigned Team")
                ) or None,
                "routing_status": "not_checked",
                "eligible_engineer_count": 0,
                "matched_engineers": [],
                "reason": None,
            }

            try:
                result = NotificationService.route_alarm_notification(
                    row.to_dict(),
                    dry_run=True,
                )

                if not isinstance(result, dict):
                    raise TypeError(
                        "Notification routing returned a non-dictionary "
                        "result."
                    )

                # A routing check must never count as a sent email.
                routed_count = max(
                    0,
                    int(result.get("routed_count", 0) or 0),
                )

                # Accept only safe identity fields.
                # Never copy email addresses into the dashboard audit.
                matched_engineers = []

                raw_engineers = result.get("matched_engineers", [])

                if isinstance(raw_engineers, list):
                    for engineer in raw_engineers:
                        if not isinstance(engineer, dict):
                            continue

                        matched_engineers.append({
                            "engineer_id": engineer.get("engineer_id"),
                            "name": engineer.get("name"),
                            "team": engineer.get("team"),
                        })

                audit_entry["routing_status"] = result.get(
                    "status", "unknown"
                )
                audit_entry["eligible_engineer_count"] = routed_count
                audit_entry["matched_engineers"] = matched_engineers

                if routed_count > 0:
                    summary["alarms_with_recipients"] += 1
                    summary["eligible_routes"] += routed_count

                else:
                    summary["alarms_without_recipients"] += 1

                    reason = cls._text(
                        result.get("reason")
                        or result.get("status")
                        or "no_eligible_recipients"
                    )

                    audit_entry["reason"] = reason

                    summary["skip_reasons"][reason] = (
                        summary["skip_reasons"].get(reason, 0) + 1
                    )

                summary["routing_audit"].append(audit_entry)

            except Exception as exc:
                summary["routing_errors"] += 1
                summary["alarms_without_recipients"] += 1

                error_name = type(exc).__name__

                audit_entry["routing_status"] = "routing_error"
                audit_entry["reason"] = error_name

                summary["routing_audit"].append(audit_entry)

                summary["skip_reasons"][error_name] = (
                    summary["skip_reasons"].get(error_name, 0) + 1
                )

                print(
                    "[ROUTING ERROR] Routing check failed: "
                    f"{error_name}",
                    flush=True,
                )

        # This method is strictly a dry-run check.
        summary["notifications_sent"] = 0

        print(
            "[ROUTING DEBUG] "
            f"Rows received={len(df)}, "
            f"alarms checked={summary['alarms_checked']}, "
            f"alarms with recipients="
            f"{summary['alarms_with_recipients']}, "
            f"routes={summary['eligible_routes']}, "
            f"errors={summary['routing_errors']}",
            flush=True,
        )

        return summary

    # ==========================================================
    # MAIN PIPELINE
    # ==========================================================

    @classmethod
    def process(cls, df):
        overall_start = time.perf_counter()

        try:
            # ==================================================
            # STAGE 1 — VALIDATION
            # ==================================================

            cls.log(1, "Validating alarm data...")
            t = time.perf_counter()

            df = DataValidator.validate(df)

            cls.timer("Validation", t)

            if df.empty:
                raise ValueError(
                    "No valid alarm records remain after validation."
                )

            # ==================================================
            # STAGE 2 — DUPLICATE FILTERING
            # ==================================================

            cls.log(2, "Removing duplicate alarms...")
            t = time.perf_counter()

            df, duplicates_removed = DuplicateFilter.remove(df)

            cls.timer("Duplicate Filter", t)

            if df.empty:
                raise ValueError(
                    "No alarm records remain after duplicate filtering."
                )

            # ==================================================
            # STAGE 3 — SUPPRESSION
            # ==================================================

            cls.log(3, "Suppressing secondary alarms...")
            t = time.perf_counter()

            df = SuppressionEngine.suppress(df)

            cls.timer("Suppression Engine", t)

            if df.empty:
                raise ValueError(
                    "No alarm records remain after suppression."
                )

            # ==================================================
            # STAGE 4 — PRIORITY CLASSIFICATION
            # ==================================================

            cls.log(4, "Classifying alarm priorities...")
            t = time.perf_counter()

            df["Priority"] = df.apply(
                lambda row: PriorityEngine.classify(
                    row.get("Alarm", ""),
                    row.get("EventState", ""),
                ),
                axis=1,
            )

            cls.timer("Priority Engine", t)

            priority_counts = (
                df["Priority"].value_counts(dropna=False).to_dict()
            )

            print("\nPRIORITY DISTRIBUTION", flush=True)
            print("-" * 50, flush=True)
            print(df["Priority"].value_counts(dropna=False), flush=True)

            # ==================================================
            # STAGE 5 — CATEGORY CLASSIFICATION
            # ==================================================

            cls.log(5, "Categorising alarms...")
            t = time.perf_counter()

            df["Category"] = df["Alarm"].apply(
                CategoryEngine.classify
            )

            cls.timer("Category Engine", t)

            print("\nCATEGORY DISTRIBUTION", flush=True)
            print("-" * 50, flush=True)
            print(df["Category"].value_counts(dropna=False), flush=True)

            # ==================================================
            # STAGE 6 — TEAM ASSIGNMENT
            # ==================================================

            cls.log(6, "Assigning response teams...")
            t = time.perf_counter()

            df["Assigned Team"] = df["Category"].apply(
                AssignmentEngine.assign
            )

            if "Status" not in df.columns:
                df["Status"] = "Open"
            else:
                df["Status"] = (
                    df["Status"]
                    .fillna("Open")
                    .astype(str)
                )

            cls.timer("Assignment Engine", t)

            print("\nTEAM DISTRIBUTION", flush=True)
            print("-" * 50, flush=True)
            print(
                df["Assigned Team"].value_counts(dropna=False),
                flush=True,
            )

            # ==================================================
            # STAGE 7 — CORRELATION DETECTION
            # ==================================================

            cls.log(7, "Detecting correlated alarms...")
            t = time.perf_counter()

            correlations = CorrelationEngine.detect(df)

            cls.timer("Correlation Engine", t)

            # ==================================================
            # STAGE 8 — FLOOD DETECTION
            # ==================================================

            cls.log(8, "Detecting alarm floods...")
            t = time.perf_counter()

            flood_report = FloodDetector.detect(df)

            cls.timer("Flood Detector", t)

            # ==================================================
            # STAGE 9 — INCIDENT GENERATION
            # ==================================================

            cls.log(9, "Generating incidents...")
            t = time.perf_counter()

            incidents = IncidentEngine.generate(df)

            cls.timer("Incident Engine", t)

            # ==================================================
            # STAGE 10 — NUISANCE ALARM DETECTION
            # ==================================================

            cls.log(10, "Detecting nuisance alarms...")
            t = time.perf_counter()

            nuisance = NuisanceDetector.detect(df)

            cls.timer("Nuisance Detector", t)

            # ==================================================
            # STAGE 11 — RECOMMENDATIONS
            # ==================================================

            cls.log(11, "Generating AI recommendations...")
            t = time.perf_counter()

            recommendations = RecommendationEngine.generate(
                df,
                incidents,
                flood_report,
            )

            cls.timer("Recommendation Engine", t)

            # ==================================================
            # STAGE 12 — DASHBOARD REPORT
            # ==================================================

            cls.log(12, "Generating dashboard report...")
            t = time.perf_counter()

            # Snapshot processed alarms before report generation.
            # This prevents report code from changing the DataFrame
            # used later for notification routing.
            routing_df = df.copy(deep=True)

            dashboard = ReportGenerator.generate(
                df=df,
                duplicates_removed=duplicates_removed,
                correlations=correlations,
                flood_report=flood_report,
                incidents=incidents,
                nuisance=nuisance,
                processing_time=0,
            )

            cls.timer("Report Generator", t)

            # ==================================================
            # ADD PIPELINE INFORMATION
            # ==================================================

            dashboard["recommendations"] = recommendations

            dashboard["priority_distribution"] = {
                str(key): int(value)
                for key, value in priority_counts.items()
            }

            dashboard["records_processed"] = int(len(df))
            dashboard["duplicates_removed"] = int(duplicates_removed)

            # Preserve processed alarm records for the API/dashboard.
            dashboard["alarms"] = df.to_dict(orient="records")

            # ==================================================
            # STAGE 13 — ENGINEER ROUTING DRY RUN
            # ==================================================

            cls.log(
                13,
                "Checking engineer notification routes (dry run)...",
            )

            t = time.perf_counter()

            dashboard["notification_routing"] = (
                cls.build_notification_routing_summary(routing_df)
            )

            cls.timer("Notification Routing", t)

            routing = dashboard["notification_routing"]

            print("\nNOTIFICATION ROUTING SUMMARY", flush=True)
            print("-" * 50, flush=True)

            print(
                f"Mode                     : {routing['mode']}",
                flush=True,
            )

            print(
                f"Alarms checked           : {routing['alarms_checked']}",
                flush=True,
            )

            print(
                "Alarms with recipients   : "
                f"{routing['alarms_with_recipients']}",
                flush=True,
            )

            print(
                "Alarms without recipients: "
                f"{routing['alarms_without_recipients']}",
                flush=True,
            )

            print(
                f"Eligible routes          : {routing['eligible_routes']}",
                flush=True,
            )

            print(
                f"Routing errors           : {routing['routing_errors']}",
                flush=True,
            )

            print(
                f"Notifications sent       : {routing['notifications_sent']}",
                flush=True,
            )

            print(
                "Priority values seen     : "
                f"{routing['priority_values_seen']}",
                flush=True,
            )

            print(
                f"Routing skip reasons     : {routing['skip_reasons']}",
                flush=True,
            )

            print(
                "Routing audit records    : "
                f"{len(routing['routing_audit'])}",
                flush=True,
            )

            # ==================================================
            # PROCESSING TIME
            # ==================================================

            dashboard["processing_time"] = round(
                time.perf_counter() - overall_start,
                2,
            )

            # ==================================================
            # FINAL SUMMARY
            # ==================================================

            print("\n" + "=" * 70, flush=True)
            print("PIPELINE PROCESSING SUMMARY", flush=True)
            print("=" * 70, flush=True)

            print(
                f"Records processed  : {len(df):,}",
                flush=True,
            )

            print(
                f"Duplicates removed : {duplicates_removed:,}",
                flush=True,
            )

            print(
                "Critical alarms    : "
                f"{priority_counts.get('Critical', 0):,}",
                flush=True,
            )

            print(
                "Major alarms       : "
                f"{priority_counts.get('Major', 0):,}",
                flush=True,
            )

            print(
                "Warning alarms     : "
                f"{priority_counts.get('Warning', 0):,}",
                flush=True,
            )

            print(
                "Information alarms : "
                f"{priority_counts.get('Information', 0):,}",
                flush=True,
            )

            print(
                f"Processing time    : {dashboard['processing_time']} sec",
                flush=True,
            )

            print("=" * 70, flush=True)
            print("ALARM PROCESSING COMPLETED", flush=True)
            print("=" * 70, flush=True)

            return dashboard

        except Exception as exc:
            raise RuntimeError(
                f"Alarm processing failed: {exc}"
            ) from exc
