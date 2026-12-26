import math
import random

from .scenario import Scenario

DT = 0.01
WHEELS = {"forward": (1, 1), "reverse": (-1, -1), "left": (-1, 1), "right": (1, -1)}


def integrate(p, left, right, robot):
    x, y, a = p
    turn = max(-robot.turn, min(robot.turn, (right - left) / robot.track)) * DT
    d = (left + right) * DT / 2
    return [
        x
        + d * math.cos(a + turn / 2)
        + robot.axle * (math.cos(a) - math.cos(a + turn)),
        y
        + d * math.sin(a + turn / 2)
        + robot.axle * (math.sin(a) - math.sin(a + turn)),
        a + turn,
    ]


class Sim:
    def __init__(self, scene=None):
        self.scene = scene or Scenario()
        self.robot = self.scene.robot
        self.pose = self.scene.start.copy()
        self.truth = self.pose.copy()
        self.random = random.Random(self.scene.seed)
        self.noise = random.Random(self.scene.seed)
        self.fault = "normal"
        self.trail = [self.pose]
        self.active = self.elapsed = self.distance = self.rotation = 0.0
        self.pickup = self.paused = False
        self.scale = 1
        self.direction = self.last = None
        self.result = "idle"
        self.cell = max(0.1, self.scene.width / 200, self.scene.height / 200)
        self.covered = set()
        self.sample()

    def sample(self):
        x, y, a = self.truth
        c, s = math.cos(a), math.sin(a)
        self.ranges = []
        for t in self.robot.sensors:
            d = self.scene.ray(
                x + t.x * c - t.y * s, y + t.x * s + t.y * c, a + t.angle
            )
            if d > self.robot.range_m:
                self.ranges.append(None)
            else:
                self.ranges.append(
                    round(
                        100
                        * max(
                            0,
                            min(
                                self.robot.range_m,
                                d + self.noise.gauss(0, self.robot.noise),
                            ),
                        )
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
        self.velocity = 0.0
        self.last = dict(
            direction=direction, cap=cap, hold=hold, requested_ms=ms, applied_ms=0
        )
        self.result = "executing"

    def step(self):
        r = self.robot
        target = r.speed * self.last["cap"] / 100
        if r.acceleration:
            target = min(target, self.velocity + r.acceleration * DT)
        if r.deceleration and not self.hold:
            target = min(
                target,
                r.deceleration
                * (self.deadline - self.tick + DT / self.scale)
                * self.scale,
            )
        self.velocity = target
        lft, right = WHEELS[self.direction]
        lft *= target * r.left * (-1 if r.reverse_left else 1)
        right *= target * r.right * (-1 if r.reverse_right else 1)
        before = self.pose
        estimate = integrate(before, lft, right, r)
        actual = lft * self.random.uniform(0.2, 0.5) if self.fault == "slip" else lft
        candidate = integrate(
            self.truth, actual * (1 - r.slip), right * (1 - r.slip), r
        )
        if self.fault != "blocked" and self.scene.clear(candidate):
            self.truth = candidate
            if self.pickup:
                self.active += DT
            x, y, a = candidate
            width = r.conveyor or r.width
            count = math.ceil(width / self.cell)
            for i in range(count + 1):
                offset = width * (i / count - 0.5)
                px, py = x - offset * math.sin(a), y + offset * math.cos(a)
                if 0 <= px < self.scene.width and 0 <= py < self.scene.height:
                    self.covered.add((int(px / self.cell), int(py / self.cell)))
        elif self.fault == "normal" and not r.slip:
            estimate = before
        self.distance += math.dist(estimate[:2], before[:2])
        self.rotation += abs(estimate[2] - before[2])
        self.pose = estimate
        self.elapsed += DT
        self.last["applied_ms"] += 10

    def advance(self, now):
        if not self.direction or self.paused:
            return
        # Deadlines and lease use wall time. Scale only the number of physics ticks.
        interval = DT / self.scale
        while self.tick + interval <= min(now, self.deadline) + 1e-8:
            self.tick += interval
            self.step()
        if self.trail[-1] != self.pose:
            self.trail = (self.trail + [self.pose])[-200:]
            self.sample()
        if now >= self.deadline:
            self.cancel("expired" if self.hold else "done")
