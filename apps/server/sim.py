import json
import math
import random
from pathlib import Path

profile = json.loads(Path("protocol/profiles.json").read_text())["synthetic"]
DT = 0.01
WHEELS = {"forward": (1, 1), "reverse": (-1, -1), "left": (-1, 1), "right": (1, -1)}


def integrate(p, l, r):
    x, y, a = p
    turn = (r - l) * DT / profile["track_m"]
    d = (l + r) * DT / 2
    return [x + d * math.cos(a + turn / 2), y + d * math.sin(a + turn / 2), a + turn]


def inside(x, y, pad=0):
    return (
        pad < x < 5 - pad
        and pad < y < 6.6 - pad
        and not (2 - pad <= x <= 2.6 + pad and 3 - pad <= y <= 3.6 + pad)
    )


class Sim:
    def __init__(self, seed=7):
        self.pose = [1.0, 1.0, 0.0]
        self.truth = self.pose.copy()
        self.random = random.Random(seed)
        self.fault = "normal"
        self.trail = [self.pose]
        self.active = 0
        self.pickup = False
        self.direction = None
        self.last = None
        self.result = "idle"
        self.sample()

    def sample(self):
        x, y, a = self.truth
        self.ranges = []
        for dx, dy, _ in profile["poses"]:
            c, s = math.cos(a), math.sin(a)
            self.ranges.append(
                next(
                    (
                        i
                        for i in range(1, 401)
                        if not inside(
                            x + (dx + i / 100) * c - dy * s,
                            y + (dx + i / 100) * s + dy * c,
                        )
                    ),
                    None,
                )
            )

    def cancel(self, reason="cancelled"):
        if self.direction:
            self.direction = None
            self.result = reason

    def move(self, now, direction, cap, ms, hold):
        self.direction = direction
        self.deadline = now + (0.25 if hold else ms / 1000)
        self.hold = hold
        self.tick = now
        self.last = dict(
            direction=direction,
            cap=cap,
            hold=hold,
            requested_ms=None if hold else ms,
            applied_ms=0,
        )
        self.result = "executing"

    def advance(self, now):
        if not self.direction:
            return
        l, r = [
            v * self.last["cap"] * 0.01 * profile["limits"]["mps"]
            for v in WHEELS[self.direction]
        ]
        while self.tick + DT <= min(now, self.deadline) + 1e-8:
            self.tick += DT
            self.last["applied_ms"] += 10
            self.pose = integrate(self.pose, l, r)
            actual = l * self.random.uniform(0.2, 0.5) if self.fault == "slip" else l
            candidate = integrate(self.truth, actual, r)
            if self.fault != "blocked" and inside(*candidate[:2], 0.25):
                self.truth = candidate
            if self.pickup and self.fault != "blocked":
                self.active += DT
        if self.trail[-1] != self.pose:
            self.trail = (self.trail + [self.pose])[-200:]
            self.sample()
        if now >= self.deadline:
            self.cancel("expired" if self.hold else "done")
