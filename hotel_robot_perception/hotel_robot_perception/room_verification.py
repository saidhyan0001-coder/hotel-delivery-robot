"""Report section 4.19: fresh, unambiguous, consecutive nearby door detections."""
from dataclasses import dataclass
from math import isfinite


@dataclass
class RoomVerifier:
    expected_tag: int
    required_frames: int
    maximum_distance_m: float
    max_age_s: float = 1.0
    consecutive: int = 0
    last_frame_s: float | None = None

    def __post_init__(self):
        if self.required_frames < 1 or self.maximum_distance_m <= 0 or self.max_age_s <= 0:
            raise ValueError("Verification thresholds must be positive")

    def reset(self):
        self.consecutive = 0
        self.last_frame_s = None

    def observe(self, detections: list, frame_s: float, now_s: float) -> bool:
        # Only independent fresh observations (not repeated cached detections).
        if not isfinite(frame_s) or not 0 <= now_s - frame_s <= self.max_age_s:
            self.reset()
            return False
        if self.last_frame_s is not None and frame_s <= self.last_frame_s:
            return False
        if self.last_frame_s is not None and frame_s - self.last_frame_s > self.max_age_s:
            self.consecutive = 0
        self.last_frame_s = frame_s
        if len(detections) != 1:
            self.consecutive = 0
            return False
        detection = detections[0]
        distance = detection.get("distance_m")
        if (detection.get("id") != self.expected_tag or
                isinstance(distance, bool) or not isinstance(distance, (int, float)) or
                not isfinite(distance) or not 0 < distance <= self.maximum_distance_m):
            self.consecutive = 0
            return False
        self.consecutive += 1
        return self.consecutive >= self.required_frames
