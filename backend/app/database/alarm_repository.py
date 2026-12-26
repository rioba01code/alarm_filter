from app.database.connection import SessionLocal
from app.models.alarm import Alarm, AlarmStaging




class AlarmRepository:

    @staticmethod
    def save(df):

        db = SessionLocal()

        try:

            for _, row in df.iterrows():

                alarm = Alarm(
                    timestamp=row.get("Timestamp", ""),
                    info=row.get("info", ""),
                    # station=row.get("Station", ""),
                    # feeder=row.get("Feeder", ""),
                    # device=row.get("Device", ""),
                    # alarm=row.get("Alarm", ""),
                    # severity=row.get("Severity", ""),
                    # priority=row.get("Priority", ""),
                    # category=row.get("Category", ""),
                    # assigned_team=row.get("Assigned Team", ""),
                    # status=row.get("Status", "Open"),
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
                .all()
            )

            if not staged_rows:
                return 0  # No more records to process

            for record in staged_rows:
                # Process the record and insert into the main alarms table)
                filtered_alarm = Alarm(
                    staging_id=record.id,
                    timestamp=record.timestamp,
                    info=record.info,
                    # timestamp=record.timestamp,
                    # station=record.station,
                    # feeder=record.feeder,
                    # device=record.device,
                    # alarm=record.alarm,
                    # severity=record.severity,
                    # priority=record.priority,
                    # category=record.category,
                    # assigned_team=record.assigned_team,
                    # status=record.status,
                )
                db.add(filtered_alarm)

                # Mark the record as processed
                record.processed = 1

            db.commit()

            return len(staged_rows)

        except Exception as e:

            db.rollback()

            raise e

        finally:

            db.close()
