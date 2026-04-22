import time
from dataclasses import dataclass, field

_COOLDOWN_SEC = 1.0


@dataclass
class SessionConfig:
    name: str
    card_last4: str
    free_limit: int
    penalty_amount: float
    ear_time_thresh: float
    gaze_time_thresh: float
    pose_time_thresh: float
    ear_thresh: float = 0.20
    gaze_thresh: float = 0.015
    roll_thresh: float = 15.0
    pitch_thresh: float = 15.0
    yaw_thresh: float = 15.0


@dataclass
class SessionState:
    config: SessionConfig
    distraction_count: int = 0
    total_charged: float = 0.0
    _prev_distracted: bool = field(default=False, repr=False)
    _last_event_time: float = field(default=0.0, repr=False)

    def update(self, is_distracted: bool):
        """
        Call once per frame.
        Returns (charged_amount | None, is_new_distraction_event).
        """
        charged = None
        new_event = is_distracted and not self._prev_distracted
        if new_event:
            now = time.perf_counter()
            if now - self._last_event_time < _COOLDOWN_SEC:
                # suppress rapid re-trigger caused by momentary face loss
                new_event = False
            else:
                self._last_event_time = now
                self.distraction_count += 1
                if self.distraction_count > self.config.free_limit:
                    charged = self.config.penalty_amount
                    self.total_charged += charged
        self._prev_distracted = is_distracted
        return charged, new_event
