from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class LogRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timestamp: datetime
    service_name: str = Field(min_length=1, max_length=100)
    endpoint: str = Field(min_length=1, max_length=500)
    status_code: int = Field(ge=100, le=599)
    latency_ms: float = Field(ge=0, le=3_600_000)
    trace_id: str = Field(min_length=1, max_length=128)
    message: str = Field(default="", max_length=4000)
    event_id: UUID | None = None

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_be_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("timestamp must include a timezone")
        return value.astimezone(timezone.utc)


class SimulationRequest(BaseModel):
    duration_minutes: int = Field(default=30, ge=5, le=240)
    requests_per_minute: int = Field(default=30, ge=1, le=1000)
    anomaly_rate: float = Field(default=0.08, ge=0, le=0.5)
    seed: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def limit_simulation_size(self) -> "SimulationRequest":
        if self.duration_minutes * self.requests_per_minute * 4 > 40_000:
            raise ValueError(
                "duration_minutes × requests_per_minute × 4 must not exceed 40,000"
            )
        return self


class Anomaly(BaseModel):
    timestamp: datetime
    service_name: str
    metric: Literal["latency_ms", "5xx_error_rate", "request_volume"]
    value: float
    z_score: float
    severity: Literal["WARNING", "CRITICAL"]
    summary: str
    trace_ids: list[str]
