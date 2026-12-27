"""Synthetic height field in metres. No sensor or localization inputs."""

import math


class Ground:
    def __init__(self, data, grid):
        self.initial = data["elevation"]
        self.target = data["target"]
        self.restricted = bytes(c == "r" for c in grid["base"])
        self.remaining = [max(0, z - self.target) for z in self.initial]
        self.area = grid["cell"] ** 2
        self.volume = sum(self.remaining) * self.area
        self.inaccessible = (
            sum(z for z, c in zip(self.remaining, grid["base"]) if c == "x") * self.area
        )
        self.removed = 0.0
        self.finished = sum(
            not restricted and depth == 0
            for restricted, depth in zip(self.restricted, self.remaining)
        )
        self.passes = [0] * len(self.initial)
        self.last = [None] * len(self.initial)
        self.history = bytearray(len(self.initial))
        self.scale = max(max(self.remaining), 1e-9)
        self.depth = bytearray(self.band(z) for z in self.remaining)
        self.cut = bytearray(b"0" * len(self.initial))

    def band(self, z):
        return 48 + min(9, math.ceil(9 * z / self.scale))

    def cell(self, i):
        remaining = self.remaining[i]
        current = min(self.initial[i], self.target + remaining)
        return dict(
            initial=self.initial[i],
            current=current,
            target=self.target,
            remaining=remaining,
            removed=max(0, self.initial[i] - current) * self.area,
            passes=self.passes[i],
            restricted=bool(self.restricted[i]),
            confidence="synthetic only",
        )

    def remove(self, i, lap, opt):
        if self.last[i] == lap or (self.passes[i] and not opt.recut):
            return 0.0
        depth = min(opt.depth, self.remaining[i])
        if depth <= 0:
            return 0.0
        self.last[i] = lap
        self.passes[i] += 1
        self.remaining[i] -= depth
        if self.remaining[i] < 1e-12:
            depth += self.remaining[i]
            self.remaining[i] = 0.0
            self.finished += 1
        self.depth[i] = self.band(self.remaining[i])
        self.cut[i] = self.band(
            max(0, self.initial[i] - self.target - self.remaining[i])
        )
        amount = depth * self.area
        self.removed += amount
        return amount

    def stats(self):
        return dict(
            initial=self.volume,
            removed=min(self.volume, self.removed),
            remaining=max(0, self.volume - self.removed),
            inaccessible=self.inaccessible,
            finished=self.finished * self.area,
            scale=self.scale,
        )
