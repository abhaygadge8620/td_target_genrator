from dataclasses import dataclass
from datetime import datetime, timezone

@dataclass(frozen=True)
class ImuTelemetry:
    heading: float
    pitch: float
    roll: float
    sequence: int
    source_timestamp_ms: int
    payload: dict

@dataclass(frozen=True)
class Sample:
    sample_id: str
    sequence: int
    timestamp: str
    pan: float
    tilt: float

def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
