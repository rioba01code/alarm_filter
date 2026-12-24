
import re

import pandas as pd


class SOEParser:
    """
    Normalize structured alarm datasets and KPLC SOE exports.

    Supports:
    - Standard structured alarm datasets.
    - KPLC Time/text SOE exports.
    - Multi-space and single-space SOE records.
    - Records with unknown voltage or incomplete metadata.

    RawText is retained for auditability. Missing values are
    never invented.
    """

    REQUIRED_COLUMNS = {
        "Timestamp",
        "Station",
        "Feeder",
        "Device",
        "Alarm",
        "Severity",
    }

    VOLTAGE_PATTERN = re.compile(
        r"^(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>kV|k)?$",
        re.IGNORECASE,
    )

    STATE_PATTERN = re.compile(
        r"(?<!\w)"
        r"(00-State|01-State|Operated|Tripped|Cleared|"
        r"Opened|Closed|Reset|Open|Close|On|Off)"
        r"(?!\w)"
        r"(?:\s+([NI]))?\s*$",
        re.IGNORECASE,
    )

    @staticmethod
    def _split_fields(text):
        """Split fixed-width SOE fields on repeated whitespace."""
        return [
            field.strip()
            for field in re.split(r"\s{2,}", text.strip())
            if field.strip()
        ]

    @classmethod
    def _normalize_voltage(cls, value):
        match = cls.VOLTAGE_PATTERN.fullmatch(value.strip())

        if not match:
            return None

        number = match.group("value")

        return f"{number} kV"

    @classmethod
    def parse_text(cls, raw_text):
        """Parse one SOE text record."""

        if pd.isna(raw_text) or not str(raw_text).strip():
            raise ValueError("Empty SOE event text")

        raw = str(raw_text).strip()

        state_match = cls.STATE_PATTERN.search(raw)

        if state_match:
            event_state = state_match.group(1)
            quality_flag = state_match.group(2)
            prefix = raw[:state_match.start()].strip()
        else:
            event_state = "Unknown"
            quality_flag = None
            prefix = raw

        if not prefix:
            raise ValueError("Missing SOE alarm description")

        # --------------------------------------------------
        # 1. Try the multi-space / fixed-width KPLC layout.
        #
        # Example:
        # MKS  132KV  Feeder 1  Circuit Breaker  Operated
        #
        # Expected fields:
        # Station | Voltage | Feeder | Equipment/Alarm
        # --------------------------------------------------

        fields = cls._split_fields(prefix)

        if len(fields) >= 3:
            voltage = cls._normalize_voltage(fields[1])

            if voltage:
                station = fields[0]
                feeder = fields[2]
                device = " ".join(fields[3:]).strip() or feeder

                if not station or not feeder:
                    raise ValueError("Incomplete fixed-width SOE record")

                return {
                    "Station": station,
                    "VoltageLevel": voltage,
                    "Feeder": feeder,
                    "Device": device,
                    "Alarm": device,
                    "Severity": "Unknown",
                    "EventState": event_state,
                    "QualityFlag": quality_flag,
                    "RawText": raw_text,
                    "ParseStatus": "Parsed",
                }

        # --------------------------------------------------
        # 2. Try the single-space KPLC layout.
        #
        # Example:
        # LOIY 220 C00 110VDC Alarm Operated
        #
        # Expected fields:
        # Station | Voltage | Device | Alarm description
        # --------------------------------------------------

        tokens = re.split(r"\s+", prefix)

        if len(tokens) >= 4:
            voltage = cls._normalize_voltage(tokens[1])

            if voltage:
                station = tokens[0]
                device = tokens[2]
                alarm_description = " ".join(tokens[3:]).strip()

                if not station or not device or not alarm_description:
                    raise ValueError("Incomplete KPLC SOE record")

                return {
                    "Station": station,
                    "VoltageLevel": voltage,
                    "Feeder": "Unknown",
                    "Device": device,
                    "Alarm": alarm_description,
                    "Severity": "Unknown",
                    "EventState": event_state,
                    "QualityFlag": quality_flag,
                    "RawText": raw_text,
                    "ParseStatus": "Parsed",
                }

        # --------------------------------------------------
        # 3. Layout with no identifiable voltage.
        # --------------------------------------------------

        if len(fields) < 2:
            raise ValueError("Insufficient SOE fields")

        station = fields[0]
        feeder = fields[1]
        device = " ".join(fields[2:]).strip() or feeder

        return {
            "Station": station,
            "VoltageLevel": "Unknown",
            "Feeder": feeder,
            "Device": device,
            "Alarm": device,
            "Severity": "Unknown",
            "EventState": event_state,
            "QualityFlag": quality_flag,
            "RawText": raw_text,
            "ParseStatus": "ParsedWithUnknownVoltage",
        }

    @classmethod
    def normalize(cls, dataframe):
        """Normalize structured alarms or Time/text SOE exports."""

        df = dataframe.copy()
        df.columns = df.columns.astype(str).str.strip()

        # Preserve already-normalized structured datasets.
        if cls.REQUIRED_COLUMNS.issubset(df.columns):
            return df

        columns = {
            column.casefold(): column
            for column in df.columns
        }

        if not {"time", "text"}.issubset(columns):
            raise ValueError(
                "Unsupported alarm data structure. Expected "
                "standard alarm columns or SOE columns: Time and text."
            )

        time_column = columns["time"]
        text_column = columns["text"]

        parsed_rows = []

        for raw_text in df[text_column]:
            try:
                parsed = cls.parse_text(raw_text)

            except ValueError:
                parsed = {
                    "Station": "Unknown",
                    "VoltageLevel": "Unknown",
                    "Feeder": "Unknown",
                    "Device": "Unknown",
                    "Alarm": (
                        str(raw_text)
                        if not pd.isna(raw_text)
                        else ""
                    ),
                    "Severity": "Unknown",
                    "EventState": "Unknown",
                    "QualityFlag": None,
                    "RawText": raw_text,
                    "ParseStatus": "Unparsed",
                }

            parsed_rows.append(parsed)

        parsed_df = pd.DataFrame(parsed_rows, index=df.index)

        parsed_df["Timestamp"] = pd.to_datetime(
            df[time_column],
            errors="coerce",
        )

        if parsed_df["Timestamp"].isna().any():
            raise ValueError(
                "SOE dataset contains invalid timestamps."
            )

        parsed_df["OriginalTime"] = df[time_column]

        return parsed_df
