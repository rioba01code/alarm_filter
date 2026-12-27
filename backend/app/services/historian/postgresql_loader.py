import pandas as pd
from sqlalchemy import create_engine, text

_ENGINE_CACHE = {}


def _get_engine(database_conf: str):
    if database_conf not in _ENGINE_CACHE:
        _ENGINE_CACHE[database_conf] = create_engine(
            database_conf,
            pool_pre_ping=True,
        )
    return _ENGINE_CACHE[database_conf]


class PostgreSQLLoader:

    # @staticmethod
    # def read(host, database, user, password, table):
    @staticmethod
    def read(
        database_conf, table: str = "alarm_staging", only_pending: bool = False
    ) -> pd.DataFrame:

        # engine = create_engine(

        #     f"postgresql://{user}:{password}@{host}/{database}"

        # )
        engine = _get_engine(database_conf)

        if only_pending and table == "alarm_staging":
            query = text(
                "SELECT id, timestamp, info, processed "
                "FROM alarm_staging "
                "WHERE processed = 0 "
                "ORDER BY id ASC"
            )
        else:

            query = f"SELECT * FROM {table}"
        with engine.connect() as conn:
            return pd.read_sql(query, conn)

    @staticmethod
    def mark_status(
        database_conf: str,
        row_ids: list[int],
        status: int,
        table: str = "alarm_staging",
    ) -> None:
        """
        Update staging row status:
            1 = processed succesfully
            2 = failed / filtered
        """
        if not row_ids:
            return
        engine = _get_engine(database_conf)
        clean_ids = [int(i) for i in row_ids]

        stmt = text(
            f'UPDATE "{table}" ' "SET processed = :status " "WHERE id = ANY(:ids)"
        )

        with engine.begin() as conn:
            conn.execute(stmt, {"status": status, "ids": clean_ids})
