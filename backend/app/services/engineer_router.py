
from app.database.engineer_repository import EngineerRepository


class EngineerRouter:
    """Route alarms to active engineers using the database directory."""

    @classmethod
    def route(
        cls,
        team: str,
        station: str | None = None,
    ) -> list[dict]:
        # Reject missing or invalid team names.
        if not isinstance(team, str) or not team.strip():
            return []

        normalized_team = team.strip().casefold()

        normalized_station = None
        if isinstance(station, str) and station.strip():
            normalized_station = station.strip().casefold()

        eligible = []

        # Read engineer records from the database.
        for engineer in EngineerRepository.list_all():

            # Only explicitly activated engineers can be selected.
            if engineer.active is not True:
                continue

            # Match the team exactly, ignoring letter case.
            if (
                not isinstance(engineer.team, str)
                or engineer.team.strip().casefold() != normalized_team
            ):
                continue

            # Basic email validation before returning a recipient.
            email = engineer.email if isinstance(engineer.email, str) else ""
            email = email.strip()

            if (
                not email
                or "@" not in email
                or any(char.isspace() for char in email)
            ):
                continue

            # If a station is supplied, require station coverage.
            stations = engineer.stations
            if not isinstance(stations, list):
                stations = []

            if normalized_station is not None:
                covers_station = any(
                    isinstance(item, str)
                    and item.strip().casefold() == normalized_station
                    for item in stations
                )

                if not covers_station:
                    continue

            eligible.append(
                {
                    "id": engineer.id,
                    "name": engineer.name,
                    "email": email,
                    "team": engineer.team,
                }
            )

        return eligible
