
import pandas as pd


class CorrelationEngine:
    """
    Optimized SCADA alarm correlation engine.

    Correlation is based on:
        - Station
        - Feeder
        - Time proximity

    Consecutive alarms within the configured time window are grouped
    together. The engine does not merge or delete source alarms.

    Output remains compatible with the dashboard, incident engine
    and AI recommendation engine.
    """

    MIN_CORRELATED_ALARMS = 2
    CORRELATION_WINDOW_SECONDS = 60

    PRIORITY_RANK = {
        "Critical": 4,
        "Major": 3,
        "Warning": 2,
        "Minor": 1,
        "Information": 0,
    }

    PRIORITY_BY_RANK = {
        4: "Critical",
        3: "Major",
        2: "Warning",
        1: "Minor",
        0: "Information",
    }

    @staticmethod
    def _prepare_dataframe(df):
        """Normalize required fields and establish chronological order."""

        if df.empty:
            return df.copy()

        result = df.copy()

        result["Timestamp"] = pd.to_datetime(
            result["Timestamp"],
            errors="coerce",
        )

        result = result.loc[
            result["Timestamp"].notna()
        ].copy()

        required_columns = [
            "Station",
            "Feeder",
            "Device",
            "Alarm",
            "Severity",
        ]

        for column in required_columns:
            if column not in result.columns:
                result[column] = "Unknown"

            result[column] = (
                result[column]
                .fillna("Unknown")
                .astype(str)
                .str.strip()
            )

        result = result.sort_values(
            ["Station", "Feeder", "Timestamp"],
            kind="stable",
        ).reset_index(drop=True)

        return result

    @classmethod
    def _assign_clusters(cls, df):
        """
        Assign a cluster number to consecutive alarms.

        A new cluster starts when the gap between consecutive alarms
        in the same station/feeder group exceeds the time window.
        """

        group_columns = ["Station", "Feeder"]

        time_gaps = (
            df.groupby(
                group_columns,
                sort=False,
                dropna=False,
            )["Timestamp"]
            .diff()
        )

        new_cluster = time_gaps.gt(
            pd.Timedelta(seconds=cls.CORRELATION_WINDOW_SECONDS)
        )

        df = df.copy()

        df["_CorrelationCluster"] = (
            new_cluster
            .groupby(
                [df["Station"], df["Feeder"]],
                sort=False,
                dropna=False,
            )
            .cumsum()
            .astype("int64")
        )

        return df

    @classmethod
    def _highest_priority(cls, cluster):
        """Determine the highest priority using the existing ranking."""

        if "Priority" not in cluster.columns:
            return "Information"

        priorities = (
            cluster["Priority"]
            .dropna()
            .astype(str)
        )

        if priorities.empty:
            return "Information"

        highest_rank = priorities.map(
            cls.PRIORITY_RANK
        ).fillna(0).max()

        return cls.PRIORITY_BY_RANK[int(highest_rank)]

    @staticmethod
    def _unique_values(series, blank_default=None):
        """
        Return unique values in their original chronological order.

        This preserves the existing output list behavior.
        """

        values = series.dropna()

        if blank_default is not None:
            values = values.replace("", blank_default)

        return values.unique().tolist()

    @staticmethod
    def _dominant_severity(cluster):
        """Return the first mode, matching the previous implementation."""

        severity = cluster["Severity"].replace(
            {"": "Unknown"}
        ).mode()

        return (
            severity.iloc[0]
            if not severity.empty
            else "Unknown"
        )

    @staticmethod
    def _dc_involved(alarm_types):
        """Detect possible DC involvement in the alarm descriptions."""

        return any(
            "dc" in str(alarm).lower()
            or "battery" in str(alarm).lower()
            or "charger" in str(alarm).lower()
            for alarm in alarm_types
        )

    @staticmethod
    def _correlation_status(alarm_count):
        if alarm_count >= 10:
            return "Highly Correlated"

        if alarm_count >= 5:
            return "Strong Common Cause"

        return "Possible Common Cause"

    @classmethod
    def detect(cls, df):
        """
        Detect correlated alarm clusters.

        Returns the same correlation record structure as the
        previous implementation.
        """

        if df is None or df.empty:
            return []

        prepared = cls._prepare_dataframe(df)

        if prepared.empty:
            return []

        # Vectorized cluster assignment replaces per-row iteration.
        prepared = cls._assign_clusters(prepared)

        cluster_columns = [
            "Station",
            "Feeder",
            "_CorrelationCluster",
        ]

        correlations = []

        # Process complete clusters rather than individual alarm rows.
        grouped = prepared.groupby(
            cluster_columns,
            sort=False,
            dropna=False,
        )

        for (station, feeder, _), cluster in grouped:

            alarm_count = len(cluster)

            if alarm_count < cls.MIN_CORRELATED_ALARMS:
                continue

            first_alarm = cluster["Timestamp"].iloc[0]
            last_alarm = cluster["Timestamp"].iloc[-1]

            duration = (
                last_alarm - first_alarm
            ).total_seconds()

            dominant_severity = cls._dominant_severity(cluster)

            highest_priority = cls._highest_priority(cluster)

            devices = cls._unique_values(
                cluster["Device"],
                blank_default="Unknown",
            )

            alarm_types = cls._unique_values(
                cluster["Alarm"],
                blank_default="Unknown",
            )

            if "Category" in cluster.columns:
                categories = cls._unique_values(
                    cluster["Category"],
                    blank_default="General",
                )
            else:
                categories = []

            if "Assigned Team" in cluster.columns:
                assigned_teams = cls._unique_values(
                    cluster["Assigned Team"],
                    blank_default="Operations",
                )
            else:
                assigned_teams = []

            correlations.append({
                "Station": station,
                "Feeder": feeder,
                "Alarm Count": alarm_count,
                "Devices": devices,
                "Alarm Types": alarm_types,
                "Categories": categories,
                "Assigned Teams": assigned_teams,
                "Dominant Severity": dominant_severity,
                "Highest Priority": highest_priority,
                "DC Involved": cls._dc_involved(alarm_types),
                "First Alarm": first_alarm,
                "Last Alarm": last_alarm,
                "Duration (Seconds)": round(duration, 2),
                "Status": cls._correlation_status(alarm_count),
            })

        # Highest priority first, then largest alarm cluster.
        correlations.sort(
            key=lambda item: (
                cls.PRIORITY_RANK.get(
                    item.get("Highest Priority", "Information"),
                    0,
                ),
                item["Alarm Count"],
            ),
            reverse=True,
        )

        return correlations
