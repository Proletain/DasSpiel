"""Deterministic RNG seeded from save state."""
import random


class GameRandom:
    """Seeded RNG — same seed + same call sequence = same results."""

    def __init__(self, seed: int = 42):
        self._initial_seed = seed
        self._rng = random.Random(seed)
        self._call_count = 0

    @property
    def seed(self) -> int:
        return self._initial_seed

    @property
    def state(self):
        return self._rng.getstate()

    @state.setter
    def state(self, s):
        self._rng.setstate(s)

    def roll_d20(self) -> int:
        self._call_count += 1
        return self._rng.randint(1, 20)

    def dice(self, count: int, sides: int) -> int:
        """Roll NdS and return sum."""
        self._call_count += 1
        return sum(self._rng.randint(1, sides) for _ in range(count))

    def roll_d100(self) -> int:
        self._call_count += 1
        return self._rng.randint(1, 100)

    def chance(self, pct: int) -> bool:
        """True if roll ≤ pct."""
        return self.roll_d100() <= pct

    def to_dict(self) -> dict:
        import base64, pickle
        return {
            "seed": self._initial_seed,
            "state_b64": base64.b64encode(pickle.dumps(self._rng.getstate())).decode("ascii"),
            "calls": self._call_count,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "GameRandom":
        import base64, pickle
        inst = cls(d["seed"])
        # Prefer binary-safe base64 state (Phase 5+)
        if "state_b64" in d:
            state = pickle.loads(base64.b64decode(d["state_b64"]))
            inst._rng.setstate(state)
        elif "state" in d:
            # Legacy JSON state (Phase 4 and earlier)
            state = d["state"]
            if isinstance(state, list):
                if len(state) >= 2 and isinstance(state[1], list):
                    state = (state[0], tuple(state[1]), state[2] if len(state) > 2 else None)
                else:
                    state = tuple(state)
            inst._rng.setstate(state)
        inst._call_count = d.get("calls", 0)
        return inst
