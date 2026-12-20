"""Exchange format for read-only irrigation estimates from TerraTwin Brain."""
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Zone(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    zone: str = Field(min_length=1, max_length=100, pattern=r"\S")
    hours: Literal[0, 1, 2, 3, 4, 6, 8]


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    farm_id: int = Field(gt=0)
    source: Literal["estimated", "simulated"]
    model_version: str = Field(min_length=1, max_length=128, pattern=r"\S")
    observed_at: AwareDatetime
    generated_at: AwareDatetime
    expires_at: AwareDatetime
    zones: list[Zone] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def validate_plan(self):
        if len({z.zone for z in self.zones}) != len(self.zones):
            raise ValueError("Duplicate zones")
        if not self.observed_at <= self.generated_at < self.expires_at:
            raise ValueError("Invalid timestamps")
        if self.expires_at - self.observed_at > timedelta(days=1):
            raise ValueError("Plan exceeds daily horizon")
        return self

    def current(self):
        return self.generated_at <= datetime.now(timezone.utc) < self.expires_at
