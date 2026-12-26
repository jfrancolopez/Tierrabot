"""Bounded, portable simulation inputs. No operator identity or execution state."""

import math
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .scenario import Scenario
from .store import Name, Strict

XY = Annotated[list[float], Field(min_length=2, max_length=2)]
Ring = Annotated[list[XY], Field(min_length=5, max_length=65)]
Weight = Annotated[float, Field(ge=0, le=100)]


class Weights(Strict):
    missed: Weight = 10
    distance: Weight = 1
    empty: Weight = 2
    turns: Weight = 1
    duration: Weight = 1
    overlap: Weight = 0.5
    reposition: Weight = 0.5
    station: Weight = 0.5


class Options(Strict):
    zone: Name = "Whole room"
    boundary: Ring | None = None
    restricted: list[Ring] = Field(default=[], max_length=12)
    station: XY | None = None
    strategy: Literal["compare", "parallel", "perimeter", "crosshatch", "cleanup"] = (
        "compare"
    )
    repeat: Literal["same", "reverse", "alternate", "nearest", "missed"] = "nearest"
    passes: int = Field(default=1, ge=1, le=10)
    width: float = Field(default=0.4, ge=0.08, le=3)
    offset: float = Field(default=0.25, ge=0, le=3)
    overlap: float = Field(default=0.12, ge=0, le=0.8)
    edge: float = Field(default=0.02, ge=0, le=3)
    margin: float = Field(default=0.03, ge=0, le=3)
    angle: float = Field(default=0, ge=0, lt=math.pi)
    auto_angle: bool = True
    turn_radius: float = Field(default=1, ge=0.05, le=8)
    target: float = Field(default=95, gt=0, le=100)
    weights: Weights = Weights()
    gallons: float = Field(default=5, ge=0.1, le=100)
    fill: float = Field(default=0.85, ge=0.05, le=1)
    depth: float = Field(default=0.002, ge=0, le=0.2)
    efficiency: float = Field(default=0.8, ge=0.01, le=1)
    expansion: float = Field(default=1.2, ge=1, le=3)
    recut: bool = False
    haul: bool = False

    @model_validator(mode="after")
    def validate_inputs(self):
        if not self.zone.strip() or not sum(self.weights.model_dump().values()):
            raise ValueError("Name the zone and set a positive weight")
        if self.haul and self.station is None:
            raise ValueError("Choose a collection station")
        return self


class Definition(Strict):
    version: Literal[1] = 1
    scene: Scenario
    options: Options
