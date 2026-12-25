"""Model-agnostic contracts: missing evidence is not a negative observation."""
from dataclasses import dataclass, field
from enum import StrEnum
import math


class DetectionState(StrEnum):
    OBSERVED = "observed"
    UNAVAILABLE = "unavailable"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class Observation:
    detector: str
    timestamp_seconds: float
    state: DetectionState
    measurements: dict[str, float | str | bool] = field(default_factory=dict)
    reason: str | None = None

    def __post_init__(self):
        if not self.detector.strip():
            raise ValueError("detector is required")
        if not math.isfinite(self.timestamp_seconds) or self.timestamp_seconds < 0:
            raise ValueError("timestamp must be finite and nonnegative")
        if not isinstance(self.state, DetectionState):
            raise ValueError("invalid detection state")
        if self.state != DetectionState.OBSERVED:
            if self.measurements:
                raise ValueError("unavailable or failed observations cannot contain measurements")
            if not self.reason:
                raise ValueError("unavailable or failed observations require a reason")
        elif not self.measurements:
            raise ValueError("observed results require measurements")
