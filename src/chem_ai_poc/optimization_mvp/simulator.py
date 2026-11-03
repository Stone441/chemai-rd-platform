"""Synthetic experiment API. Never imported by strategies; not a security sandbox."""
import hashlib
import random
from .domain import Feedback, GRID


def experiment(point, seed, experiment_id=None):
    if point not in GRID:
        raise ValueError("outside public parameter constraint")
    x, y = point
    # Point-indexed randomness makes identical experiments identical across policies.
    key = f"synthetic-v1:{seed}:{x}:{y}".encode()
    rng = random.Random(int.from_bytes(hashlib.sha256(key).digest()[:8], "big"))
    if (x, y) == (9, 5):
        return Feedback(point, "failed", reason="synthetic equipment failure", experiment_id=experiment_id)
    if (x, y) == (8, 6):
        return Feedback(point, "missing", reason="synthetic measurement missing", experiment_id=experiment_id)
    a, b = x / 10, y / 10
    objective = 0.96 - 0.75 * (a - 0.7) ** 2 - 1.1 * (b - 0.5) ** 2 + rng.gauss(0, 0.01)
    secondary = 0.95 - 0.38 * a - 0.25 * b + rng.gauss(0, 0.005)
    return Feedback(point, "success", round(objective, 6), round(secondary, 6), experiment_id=experiment_id)
