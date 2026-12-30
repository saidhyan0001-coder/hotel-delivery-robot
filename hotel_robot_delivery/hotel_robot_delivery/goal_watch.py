"""Single-flight Nav2 action tokens and deadlines for the simulation workflow."""
import math


class GoalWatch:
    def __init__(self, timeout_s):
        if timeout_s is not None and (type(timeout_s) not in (int, float) or
                                      not math.isfinite(timeout_s) or timeout_s <= 0):
            raise ValueError("Navigation action timeout must be positive")
        self.timeout_s = timeout_s
        self.serial = 0
        self.active = None
        self.deadline = None

    def start(self, now):
        if self.active is not None:
            raise RuntimeError("A navigation action is already pending")
        self.serial += 1
        self.active = self.serial
        self.deadline = now + self.timeout_s if self.timeout_s is not None else None
        return self.active

    def accepts(self, token):
        return self.active == token and self.active is not None

    def close(self, token):
        if not self.accepts(token):
            return False
        self.active = self.deadline = None
        return True

    def expired(self, now):
        return self.active if self.active is not None and self.deadline is not None and now >= self.deadline else None
