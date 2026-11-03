"""Public contract: dimensionless synthetic points and observed feedback only."""
from dataclasses import dataclass
from typing import Optional

Point = tuple[int, int]  # grid coordinates, each 0..10
GRID = tuple((x, y) for x in range(11) for y in range(11) if x + y <= 15)
INITIAL = ((2, 2), (4, 3), (2, 6))
BUDGET = 15  # includes initial experiments; rejections do not consume experiments
TARGET = 0.88
CONSTRAINT = 0.55  # observed synthetic secondary score must be >= this
SEEDS = tuple(range(20))
VERSION = "synthetic-v1"

@dataclass(frozen=True)
class Feedback:
    point: Point
    status: str  # success, failed, missing
    objective: Optional[float] = None
    secondary: Optional[float] = None
    reason: str = ""

    @property
    def feasible(self):
        return (self.status == "success" and self.objective is not None
                and self.secondary is not None and self.secondary >= CONSTRAINT)
