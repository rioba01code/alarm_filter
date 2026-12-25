
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator


def validate_email(value: str) -> str:
    value = value.strip()

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise ValueError("Enter a valid email address.")

    return value


def clean_stations(values: list[str]) -> list[str]:
    cleaned = []
    seen = set()

    for station in values:
        if not isinstance(station, str):
            raise ValueError("Every station must be a string.")

        station = station.strip()

        if not station:
            raise ValueError("Station names cannot be blank.")

        key = station.casefold()

        if key not in seen:
            cleaned.append(station)
            seen.add(key)

    return cleaned


class EngineerCreate(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=254)
    team: str = Field(min_length=1, max_length=100)
    stations: list[str] = Field(default_factory=list)
    active: bool = False

    @field_validator("id", "name", "team")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("This field cannot be blank.")

        return value

    @field_validator("email")
    @classmethod
    def validate_email_address(cls, value: str) -> str:
        return validate_email(value)

    @field_validator("stations")
    @classmethod
    def validate_station_names(cls, values: list[str]) -> list[str]:
        return clean_stations(values)


class EngineerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    email: str | None = Field(default=None, min_length=3, max_length=254)
    team: str | None = Field(default=None, min_length=1, max_length=100)
    stations: list[str] | None = None
    active: bool | None = None

    @field_validator("name", "team")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("This field cannot be blank.")

        return value

    @field_validator("email")
    @classmethod
    def validate_optional_email(cls, value: str | None) -> str | None:
        if value is None:
            return value

        return validate_email(value)

    @field_validator("stations")
    @classmethod
    def validate_optional_stations(
        cls, values: list[str] | None
    ) -> list[str] | None:
        if values is None:
            return values

        return clean_stations(values)


class EngineerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    team: str
    stations: list[str]
    active: bool
