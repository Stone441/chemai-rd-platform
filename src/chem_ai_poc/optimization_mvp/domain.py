"""Public contract: dimensionless synthetic points and observed feedback only."""
from dataclasses import dataclass
from typing import Optional
import math
from numbers import Real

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

    experiment_id: Optional[str] = None

    @property
    def feasible(self):
        return self.is_feasible(CONSTRAINT)

    def validate(self, expected_point=None, expected_id=None):
        if (not isinstance(self.point, tuple) or len(self.point) != 2
                or any(type(v) is not int for v in self.point) or self.point not in GRID):
            raise ValueError("invalid feedback point")
        if expected_point is not None and self.point != expected_point:
            raise ValueError("feedback point mismatch")
        if expected_id is not None and self.experiment_id != expected_id:
            raise ValueError("feedback experiment_id mismatch")
        if self.status not in ("success", "failed", "missing"):
            raise ValueError("invalid feedback status")
        for value in (self.objective, self.secondary):
            if value is not None:
                finite_number(value)
        if self.status == "success" and (self.objective is None or self.secondary is None):
            raise ValueError("success requires both measurements")
        if self.status == "failed" and (self.objective is not None or self.secondary is not None):
            raise ValueError("failed experiment cannot contain measurements")
        if self.status == "missing" and self.objective is not None and self.secondary is not None:
            raise ValueError("missing status requires an absent measurement")
        if not isinstance(self.reason, str) or (self.status != "success" and not self.reason.strip()):
            raise ValueError("failed/missing feedback requires a reason")

    def is_feasible(self, constraint):
        self.validate()
        finite_number(constraint)
        return self.status == "success" and self.secondary >= constraint


def finite_number(value):
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise ValueError("measurement/config must be a finite real number")
