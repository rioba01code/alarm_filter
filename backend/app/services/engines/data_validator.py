
import pandas as pd

from app.services.historian.soe_parser import SOEParser


class DataValidator:
    """
    Validate normalized SCADA alarm records.

    Supports:
        - Standard structured alarm CSV/Excel files
        - KPLC two-column Time/text SOE exports

    Responsibilities:
        - Normalize supported input formats
        - Verify required fields
        - Validate timestamps
        - Preserve original event information
        - Remove invalid or duplicate records
        - Sort events chronologically
    """

    REQUIRED_COLUMNS = [
        "Timestamp",
        "Station",
        "Feeder",
        "Device",
        "Alarm",
        "Severity",
    ]

    @classmethod
    def validate(cls, df):

        if not isinstance(df, pd.DataFrame):
            raise ValueError(
                "Alarm data must be a pandas DataFrame."
            )

        if df.empty:
            raise ValueError(
                "The uploaded alarm dataset is empty."
            )

        # ----------------------------------------
        # Normalize column names
        # ----------------------------------------

        df = df.copy()

        df.columns = (
            df.columns.astype(str).str.strip()
        )

        # ----------------------------------------
        # Remove duplicate column names
        # ----------------------------------------

        df = df.loc[:, ~df.columns.duplicated()].copy()

        # ----------------------------------------
        # Normalize supported alarm formats
        # ----------------------------------------

        if not set(cls.REQUIRED_COLUMNS).issubset(df.columns):
            df = SOEParser.normalize(df)

        # ----------------------------------------
        # Check required columns
        # ----------------------------------------

        missing = [
            column
            for column in cls.REQUIRED_COLUMNS
            if column not in df.columns
        ]

        if missing:
            raise ValueError(
                "Missing required columns: "
                + ", ".join(missing)
            )

        # ----------------------------------------
        # Remove completely empty rows
        # ----------------------------------------

        df = df.dropna(how="all").copy()

        # ----------------------------------------
        # Convert timestamps
        # ----------------------------------------

        df["Timestamp"] = pd.to_datetime(
            df["Timestamp"],
            errors="coerce",
        )

        # ----------------------------------------
        # Remove invalid timestamps
        # ----------------------------------------

        df = df[
            df["Timestamp"].notna()
        ].copy()

        # ----------------------------------------
        # Remove records without alarm text
        # ----------------------------------------

        df = df[
            df["Alarm"].notna()
        ].copy()

        df["Alarm"] = (
            df["Alarm"].astype(str).str.strip()
        )

        df = df[
            df["Alarm"].ne("")
        ].copy()

        # ----------------------------------------
        # Fill missing descriptive fields
        # ----------------------------------------

        for column in [
            "Station",
            "Feeder",
            "Device",
        ]:
            df[column] = (
                df[column]
                .fillna("Unknown")
                .astype(str)
                .str.strip()
                .replace("", "Unknown")
            )

        # ----------------------------------------
        # Handle missing severity
        # ----------------------------------------

        df["Severity"] = (
            df["Severity"]
            .fillna("Unknown")
            .astype(str)
            .str.strip()
            .replace("", "Unknown")
        )

        # ----------------------------------------
        # Preserve SOE metadata
        # ----------------------------------------

        if "ParseStatus" in df.columns:
            df["ParseStatus"] = (
                df["ParseStatus"].fillna("Unparsed")
            )

        if "EventState" in df.columns:
            df["EventState"] = (
                df["EventState"].fillna("Unknown")
            )

        # ----------------------------------------
        # Remove exact duplicate records
        # ----------------------------------------

        df = df.drop_duplicates()

        # ----------------------------------------
        # Sort events chronologically
        # ----------------------------------------

        df = df.sort_values(
            by="Timestamp",
            kind="stable",
        ).reset_index(drop=True)

        if df.empty:
            raise ValueError(
                "No valid alarm records remain after validation."
            )

        return df
