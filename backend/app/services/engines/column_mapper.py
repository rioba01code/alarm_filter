
import pandas as pd


class ColumnMapper:
    """
    Map alternative historian column names to the
    standardized SCADA alarm schema.

    KPLC two-column SOE event parsing is handled
    separately by SOEParser.
    """

    COLUMN_MAP = {
        "Timestamp": [
            "Timestamp",
            "Time",
            "DateTime",
            "Occurrence Time",
            "Date",
            "Date/Time",
        ],
        "Station": [
            "Station",
            "Substation",
            "Site",
            "Location",
        ],
        "Region": [
            "Region",
            "Area",
            "Zone",
        ],
        "Feeder": [
            "Feeder",
            "Bay",
            "Circuit",
        ],
        "Device": [
            "Device",
            "Equipment",
            "IED",
            "Asset",
        ],
        "Alarm": [
            "Alarm",
            "Message",
            "Description",
            "Alarm Text",
            "Event",
            "Text",
        ],
        "Severity": [
            "Severity",
            "Level",
            "Priority",
        ],
        "Status": [
            "Status",
            "Alarm Status",
        ],
    }

    @classmethod
    def normalize(cls, df):
        """
        Normalize structured alarm column names.

        Does not interpret KPLC SOE text or invent
        missing operational information.
        """

        if not isinstance(df, pd.DataFrame):
            raise ValueError(
                "ColumnMapper requires a pandas DataFrame."
            )

        result = df.copy()

        result.columns = [
            str(column).strip()
            for column in result.columns
        ]

        # Preserve Time/text SOE columns for SOEParser.
        source_columns = {
            column.lower(): column
            for column in result.columns
        }

        if (
            "time" in source_columns
            and "text" in source_columns
            and len(result.columns) == 2
        ):
            return result

        aliases = {}

        for standard, names in cls.COLUMN_MAP.items():
            for name in names:
                aliases[name.casefold()] = standard

        rename_map = {}
        existing = set(result.columns)

        for column in result.columns:
            standard = aliases.get(column.casefold())

            if standard is None or column == standard:
                continue

            # Avoid overwriting an existing canonical field.
            if standard in existing:
                continue

            if standard in rename_map.values():
                continue

            rename_map[column] = standard
            existing.add(standard)

        return result.rename(columns=rename_map)
