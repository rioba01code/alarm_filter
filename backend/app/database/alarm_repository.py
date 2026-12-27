import pandas as pd
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.database.connection import SessionLocal
from app.models.alarm import Alarm, AlarmStaging
from app.services.historian.soe_parser import SOEParser


class AlarmRepository:

    @staticmethod
    def save(df):

        db = SessionLocal()

        try:

            for _, row in df.iterrows():

                alarm = Alarm(
                    timestamp=row.get("Timestamp", ""),
                    info=row.get("info", ""),
                    station=row.get("Station", ""),
                    feeder=row.get("Feeder", ""),
                    device=row.get("Device", ""),
                    alarm=row.get("Alarm", ""),
                    severity=row.get("Severity", ""),
                    priority=row.get("Priority", ""),
                    category=row.get("Category", ""),
                    assigned_team=row.get("Assigned Team", ""),
                    status=row.get("Status", "Open"),
                )

                db.add(alarm)

            db.commit()

        except Exception as e:

            db.rollback()

            raise e

        finally:

            db.close()

    @staticmethod
    def process_staging_batch(batch_size, int=250) -> int:
        db = SessionLocal()

        try:

            # Fetch a batch of unprocessed records from the staging table
            staged_rows = (
                db.query(AlarmStaging)
                .filter(AlarmStaging.processed == 0)
                .order_by(AlarmStaging.id.asc())
                .limit(batch_size)
                .with_for_update(skip_locked=True)
                .all()
            )

            if not staged_rows:
                return 0  # No more records to process

            # Build a dataframe matching SOE Colums

            raw_df = pd.DataFrame(
                [
                    {
                        "staging_id": record.id,
                        "Time": record.timestamp or "",
                        "text": record.info or "",
                    }
                    for record in staged_rows
                ]
            )
            try:
                parsed_df = SOEParser.normalize(raw_df)
            except Exception as parse_err:
                # mark batch as failed do poisoned rows dont stall queue
                for record in staged_rows:
                    record.processed = 2
                db.commit()
                print(
                    f"[SOEPARSER Error] Marked {len(staged_rows)} row(s) as failed: {parse_err}"
                )
                return len(staged_rows)

            # map parsed records back by staging id or index fallback
            parsed_records = parsed_df.to_dict(orient="records")

            values_to_insert = []
            for idx, record in enumerate(staged_rows):
                parsed = parsed_records[idx] if idx < len(parsed_records) else {}

                values_to_insert.append(
                    {
                        "staging_id": record.id,
                        "timestamp": str(
                            parsed.get("Timestamp") or record.timestamp or ""
                        ),
                        "info": record.info,
                        "station": parsed.get("Station"),
                        "feeder": parsed.get("Feeder"),
                        "device": parsed.get("Device"),
                        "alarm": parsed.get("Alarm"),
                        "severity": parsed.get("Severity"),
                        "priority": parsed.get("Priority"),
                        "category": parsed.get("Category"),
                        "assigned_team": parsed.get("Assigned Team"),
                        "status": parsed.get("Status") or "Open",
                    }
                )
                record.processed = 1
                if values_to_insert:
                    stmt = (
                        pg_insert(Alarm)
                        .values(values_to_insert)
                        .on_conflict_do_nothing(index_elements=["staging_id"])
                    )
            db.execute(stmt)
            db.commit()
            return len(staged_rows)

        except Exception as e:
            db.rollback()
            raise e

        finally:
            db.close()

        #     for record in staged_rows:
        #         # Process the record and insert into the main alarms table)
        #         filtered_alarm = Alarm(
        #             staging_id=record.id,
        #             timestamp=record.timestamp,
        #             info=record.info,
        #             timestamp=record.timestamp,
        #             station=record.station,
        #             feeder=record.feeder,
        #             device=record.device,
        #             alarm=record.alarm,
        #             severity=record.severity,
        #             priority=record.priority,
        #             category=record.category,
        #             assigned_team=record.assigned_team,
        #             status=record.status,
        #         )
        #         db.add(filtered_alarm)

        #         # Mark the record as processed
        #         record.processed = 1

        #     db.commit()

        #     return len(staged_rows)

        # except Exception as e:

        #     db.rollback()

        #     raise e

        # finally:

        #     db.close()
