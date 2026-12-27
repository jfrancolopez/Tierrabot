"""Simulation only. Metres, radians CCW, obstacle coordinates are centres."""

import json
import math
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .store import Length, Name, Strict

profile = json.loads(Path("protocol/profiles.json").read_text())["synthetic"]
Offset = Annotated[float, Field(ge=-5, le=5)]
Positive = Annotated[float, Field(gt=0, le=100000)]
Trim = Annotated[float, Field(ge=0, le=2)]


class Sensor(Strict):
    x: Offset
    y: Offset
    angle: float = Field(default=0, ge=-math.pi, le=math.pi)


class Calibration(Strict):
    encoder_ppr: Positive | None = None
    gear_ratio: Positive | None = None
    min_pwm: int | None = Field(default=None, ge=0, le=255)
    current_a: Positive | None = None
    voltage_v: Positive | None = None
    stopping_m: Positive | None = None


class Robot(Strict):
    name: Name = "TierraBot Prototype 01"
    length: Length = profile["footprint_m"][0]
    width: Length = profile["footprint_m"][1]
    diameter: float = Field(default=profile["diameter_m"], ge=0.01, le=2)
    track: float = Field(default=profile["track_m"], ge=0.05, le=5)
    axle: Offset = 0
    speed: float = Field(default=profile["limits"]["mps"], gt=0, le=2)
    turn: float = Field(
        default=2 * profile["limits"]["mps"] / profile["track_m"], gt=0, le=10
    )
    acceleration: float = Field(default=0, ge=0, le=20)
    deceleration: float = Field(default=0, ge=0, le=20)
    left: Trim = 1
    right: Trim = 1
    reverse_left: bool = False
    reverse_right: bool = False
    slip: float = Field(default=0, ge=0, le=1)
    sensors: list[Sensor] = Field(
        default=[Sensor(x=x, y=y, angle=a) for x, y, a in profile["poses"]],
        min_length=2,
        max_length=2,
    )
    range_m: float = Field(default=4, ge=0.02, le=50)
    noise: float = Field(default=0, ge=0, le=1)
    conveyor: float | None = Field(default=None, ge=0.01, le=5)
    bucket_gal: Literal[5, 10] = 5
    battery_wh: Positive | None = None
    measured: Calibration = Calibration()

    @model_validator(mode="after")
    def dimensions(self):
        if (
            not self.name.strip()
            or self.axle > 0
            or -self.axle > self.length / 2
            or self.track > self.width
            or max(self.width, self.length) > 5
        ):
            raise ValueError("Check name, track and rear axle inside chassis")
        return self


class Shape(Strict):
    kind: Literal["rectangle", "circle"]
    x: float
    y: float
    width: Length
    height: Length
    exclusion: bool = False

    @property
    def half(self):
        return self.width / 2, (
            self.width if self.kind == "circle" else self.height
        ) / 2


class PlacementDraft(Strict):
    name: Name = "Demo"
    width: Length = 5
    height: Length = 6.6
    grid: float = Field(default=0.5, ge=0.05, le=20)
    margin: float = Field(default=0.15, ge=0, le=5)
    seed: int = Field(default=7, ge=0, le=2147483647)
    start: list[float] = Field(default=[0.4, 0.4, 0.0], min_length=3, max_length=3)
    shapes: list[Shape] = Field(
        default=[Shape(kind="rectangle", x=2.3, y=3.3, width=0.6, height=0.6)],
        max_length=48,
    )
    robot: Robot = Robot()

    @model_validator(mode="after")
    def validate_room(self):
        if not self.name.strip() or not 0 <= self.start[2] < math.tau:
            raise ValueError("Invalid name or heading")
        for o in self.shapes:
            u, v = o.half
            if not (u <= o.x <= self.width - u and v <= o.y <= self.height - v):
                raise ValueError("Object outside room")
        return self

    def clear(self, p, margin=0):
        """Separating axes for rectangle pairs; closest point for disks."""
        x, y, a = p
        c, s = math.cos(a), math.sin(a)
        l, w = self.robot.length / 2, self.robot.width / 2
        ex, ey = abs(c) * l + abs(s) * w, abs(s) * l + abs(c) * w
        if (
            min(x - ex, self.width - x - ex, y - ey, self.height - y - ey)
            < margin - 1e-10
        ):
            return False
        for o in self.shapes:
            u, v = o.half
            dx, dy = o.x - x, o.y - y
            if abs(dx) > ex + u or abs(dy) > ey + v:
                continue
            f, b = abs(dx * c + dy * s), abs(dy * c - dx * s)
            if o.kind == "circle":
                if math.hypot(max(0, f - l), max(0, b - w)) <= u:
                    return False
            elif f <= l + abs(c) * u + abs(s) * v and b <= w + abs(s) * u + abs(c) * v:
                return False
        return True

    def ray(self, x, y, a):
        """Nearest positive intersection. Virtual keep-outs do not reflect."""
        dx, dy = math.cos(a), math.sin(a)
        if not (0 <= x <= self.width and 0 <= y <= self.height):
            return 0.0
        best = min(
            ((limit if d > 0 else 0) - p) / d
            for p, d, limit in [(x, dx, self.width), (y, dy, self.height)]
            if abs(d) > 1e-12
        )
        for obj in self.shapes:
            if obj.exclusion:
                continue
            u, v = obj.half
            px, py = obj.x - x, obj.y - y
            if obj.kind == "circle":
                along = px * dx + py * dy
                gap = u * u - (px * dy - py * dx) ** 2
                if gap >= 0 and along + math.sqrt(gap) >= 0:
                    best = min(best, max(0, along - math.sqrt(gap)))
            else:
                low, high = 0.0, best
                for p, d, h in [(px, dx, u), (py, dy, v)]:
                    if abs(d) < 1e-12:
                        if abs(p) > h:
                            high = -1
                        continue
                    t1, t2 = (p - h) / d, (p + h) / d
                    low, high = max(low, min(t1, t2)), min(high, max(t1, t2))
                if low <= high:
                    best = low
        return best


class Scenario(PlacementDraft):
    @model_validator(mode="after")
    def validate_start(self):
        if not self.clear(self.start, self.margin):
            raise ValueError("Start intersects wall, margin or object")
        return self
