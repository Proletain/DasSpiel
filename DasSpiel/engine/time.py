"""Game time tracking — minutes since start."""
from __future__ import annotations

MINUTES_PER_HOUR = 60
MINUTES_PER_DAY = 1440


class GameTime:
    """Tracks in-game minutes. Day 1 starts at 06:00."""

    def __init__(self, minute: int = 360):  # 06:00 Day 1
        self.minute = minute

    @property
    def day(self) -> int:
        return self.minute // MINUTES_PER_DAY + 1

    @property
    def hour(self) -> int:
        return (self.minute % MINUTES_PER_DAY) // MINUTES_PER_HOUR

    @property
    def minute_of_hour(self) -> int:
        return self.minute % MINUTES_PER_HOUR

    @property
    def total_minutes(self) -> int:
        return self.minute

    def advance(self, minutes: int):
        if minutes < 0:
            raise ValueError(f"Cannot advance by negative minutes: {minutes}")
        self.minute += minutes

    def time_period(self) -> str:
        h = self.hour
        if 5 <= h <= 7:
            return "清晨"
        elif 8 <= h <= 11:
            return "上午"
        elif 12 <= h <= 13:
            return "正午"
        elif 14 <= h <= 17:
            return "下午"
        elif 18 <= h <= 20:
            return "傍晚"
        else:
            return "夜晚"

    def is_night(self) -> bool:
        return self.hour >= 21 or self.hour <= 4

    def is_in_range(self, start_hour: int, start_min: int, end_hour: int, end_min: int) -> bool:
        """Check if current time falls within [start, end] handling cross-midnight spans."""
        cur = self.hour * 60 + self.minute_of_hour
        s = start_hour * 60 + start_min
        e = end_hour * 60 + end_min
        if s <= e:
            return s <= cur <= e
        else:
            return cur >= s or cur <= e

    def time_str(self) -> str:
        return f"Day {self.day} {self.hour:02d}:{self.minute_of_hour:02d}"

    def __repr__(self):
        return f"GameTime({self.time_str()})"

    def to_dict(self) -> dict:
        return {"minute": self.minute}

    @classmethod
    def from_dict(cls, d: dict) -> "GameTime":
        return cls(d["minute"])
