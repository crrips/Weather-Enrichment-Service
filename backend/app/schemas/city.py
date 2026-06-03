from datetime import datetime

from pydantic import BaseModel, field_validator


class WeatherSnapshotResponse(BaseModel):
    temperature: float | None
    humidity: int | None
    description: str | None
    fetched_at: datetime

    model_config = {"from_attributes": True}


class CityCreate(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def normalize_name(cls, v: str) -> str:
        return v.strip().title()


class CityResponse(BaseModel):
    id: int
    name: str
    created_at: datetime
    latest_weather: WeatherSnapshotResponse | None = None

    model_config = {"from_attributes": True}
