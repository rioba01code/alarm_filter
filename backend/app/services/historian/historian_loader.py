from pathlib import Path


import pandas as pd
import os


from app.services.engines.column_mapper import ColumnMapper
from app.services.historian.csv_loader import CSVLoader
from app.services.historian.excel_loader import ExcelLoader
from app.services.historian.soe_parser import SOEParser
from app.services.historian.postgresql_loader import PostgreSQLLoader

database_conf = os.getenv(
    "DATABASE_URL",
    "postgresql://alarm_filter_user:postgres_pass@db:5432/alarm_filter",
)


class HistorianLoader:
    """
    Load and normalize SCADA historian files.

    Supported:
      - Standard structured alarm datasets
      - KPLC Time/text SOE exports, including extra metadata columns
      - Structured datasets with recognized column aliases

    Uploaded files are parsed in memory. This loader does not
    persist alarm records to the application database.
    """

    SUPPORTED_FORMATS = {
        ".csv": CSVLoader,
        ".xlsx": ExcelLoader,
        ".xls": ExcelLoader,
        ".db": PostgreSQLLoader,
    }

    @classmethod
    def load(cls, filename, contents):
        loader_mode = os.getenv("LOADER", "").strip().lower()
        if loader_mode == "db":
            loader = PostgreSQLLoader
        else:
            extension = Path(filename).suffix.lower()
            loader = cls.SUPPORTED_FORMATS.get(extension)
            if loader is None:
                raise ValueError(f"Unsupported file format: {extension}")

        if loader is PostgreSQLLoader:
            db_url = (
                contents if isinstance(contents, str) and contents else database_conf
            )
            target_table = os.getenv("HISTORIAN_TABLE", "alarms")
            only_pending = filename == "live_pending.db"
            df = loader.read(db_url, table=target_table, only_pending=only_pending)

            # map staging table columns (timestamp, info)
            rename_map = {}
            for col in df.columns:
                if col.casefold() == "timestamp":
                    rename_map[col] = "time"
                elif col.casefold() == "info":
                    rename_map[col] = "text"
            if rename_map:
                df = df.rename(columns=rename_map)

        else:
            df = loader.read(contents)

        if not isinstance(df, pd.DataFrame):
            raise ValueError("File loader did not return a DataFrame.")

        if df.empty:
            raise ValueError("Uploaded historian file contains no records.")

        df = df.copy()
        df.columns = [str(column).strip() for column in df.columns]

        if df.columns.duplicated().any():
            raise ValueError("Uploaded file contains duplicate column names.")

        column_names = {column.casefold() for column in df.columns}

        required = SOEParser.REQUIRED_COLUMNS

        # Prefer an already-structured alarm dataset when its
        # required canonical columns are present.
        if required.issubset(set(df.columns)):
            return SOEParser.normalize(df)

        # Recognize KPLC SOE exports even when they contain
        # additional metadata columns beyond Time and text.
        if {"time", "text"}.issubset(column_names):
            return SOEParser.normalize(df)

        # Normalize structured datasets with alternative aliases.
        df = ColumnMapper.normalize(df)

        if not required.issubset(set(df.columns)):
            missing = sorted(required - set(df.columns))

            raise ValueError(
                "Unsupported structured alarm dataset. "
                "Missing fields: " + ", ".join(missing)
            )

        return SOEParser.normalize(df)
