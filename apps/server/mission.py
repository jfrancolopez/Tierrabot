"""Single-owner simulation only. Planning is disposable, execution is never persisted."""

import asyncio
import json
import math
import os
import secrets
import sys
import time

from .mission_config import Definition, Options
from .terrain import Ground


async def worker(request):
    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "apps.server.planner",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        env={**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
    )
    try:
        raw, _ = await asyncio.wait_for(
            proc.communicate(json.dumps(request).encode()), 22
        )
        if proc.returncode or not raw:
            raise ValueError("Worker resource limit or invalid geometry")
        data = await asyncio.to_thread(json.loads, raw)
        if "error" in data:
            raise ValueError(data["error"])
        return data
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.wait()


class Mission:
    def __init__(self, scene, options=None):
        self.options = options or Options(
            width=scene.robot.conveyor or 0.4,
            offset=scene.robot.length / 2,
            gallons=scene.robot.bucket_gal,
        )
        self.token = secrets.token_hex(8)
        self.phase = "Draft"
        self.error = ""
        self.job = None
        self.plan = None
        self.serial = 0
        self.index = self.crossing = 0
        self.distance = self.work = self.duration = self.total = self.bucket = 0.0
        self.turns = self.replacements = self.count = self.overlap = 0
        self.turning = False
        self.cells = []
        self.cuts = []
        self.trace = []
        self.skipping = False
        self.trip = []
        self.back = []
        self.stage = "work"
        self.checkpoint = None
        self.moving = False
        self.tick = 0.0
        self.skipped = 0
        self.cut_index = None
        self.ground = None
        self.analysis = None

    @property
    def running(self):
        return self.phase == "Running"

    @property
    def occupied(self):
        return self.phase in ("Planning", "Running", "Paused", "Waiting for bucket")

    def halt(self, phase):
        if self.job and not self.job.done():
            self.job.cancel()
        self.phase = phase
        self.moving = False
        self.serial += 1

    def generate(self, scene, pose, cuts, selection=None):
        self.phase = "Planning"
        self.trace = [pose[:2]]
        self.cuts = cuts
        self.job = asyncio.create_task(self.generate_async(scene, pose, selection))

    def analyze(self, request):
        old = self.phase
        self.phase = "Planning"

        async def compute():
            try:
                result = await worker(request)
            except (OSError, TimeoutError, ValueError, MemoryError) as exc:
                result = {"error": str(exc)[:150] or "Analysis timed out"}
            if self.phase == "Planning":
                self.analysis = dict(id=request["id"], **result)
                self.phase = old
                self.serial += 1

        self.job = asyncio.create_task(compute())

    def prepare(self):
        if self.ground is None:
            self.ground = Ground(self.plan["ground"], self.plan["grid"])
        self.cells = list(self.plan["grid"]["base"])
        self.ground.inaccessible = (
            sum(z for z, c in zip(self.ground.remaining, self.cells) if c == "x")
            * self.ground.area
        )
        # Exact strip boundaries can differ from sampled hits. Reuse actual
        # crossing history for live progress, not the prior polygon estimate.
        self.cells = ["." if c == "1" else c for c in self.cells]
        for i, n in enumerate(self.ground.history):
            if n:
                self.cells[i] = str(n)
        self.count = sum(c in ("1", "2") for c in self.cells)

    async def generate_async(self, scene, pose, selection):
        try:
            result = await worker(
                dict(
                    definition=Definition(
                        scene=scene, options=self.options
                    ).model_dump(),
                    start=pose,
                    cuts=self.cuts,
                    selection=selection,
                )
            )
            if self.phase != "Planning":
                return
            self.plan = result
            self.prepare()
            self.phase = "Ready"
        except (OSError, TimeoutError, ValueError, MemoryError) as exc:
            self.error = str(exc)[:200] or "Planning timed out"
            self.phase = "Faulted"
        finally:
            self.serial += 1

    @property
    def capacity(self):
        return self.options.gallons * 3.785411784 * self.options.fill

    @property
    def lap(self):
        if not self.plan:
            return 0
        segments = self.plan["segments"]
        return segments[min(self.index, len(segments) - 1)][3]

    def public(self):
        if not self.plan:
            return None
        return {
            k: v for k, v in self.plan.items() if k not in ("hits", "hauls", "ground")
        }

    def stats(self):
        plan = self.plan
        area = self.count * plan["grid"]["cell"] ** 2 if plan else 0.0
        return dict(
            token=self.token,
            terrain=self.ground.stats() if plan and self.ground else None,
            phase=self.phase,
            error=self.error,
            index=self.index,
            lap=self.lap,
            passes=self.lap if self.phase == "Completed" else max(0, self.lap - 1),
            distance=self.distance,
            productive=self.work,
            elapsed=self.duration,
            turns=self.turns,
            covered=min(plan["area"], area) if plan else 0.0,
            overlap=self.overlap * plan["grid"]["cell"] ** 2 if plan else 0.0,
            bucket=self.bucket,
            capacity=self.capacity,
            total=self.total,
            replacements=self.replacements,
            stage=self.stage,
            checkpoint=self.checkpoint,
            skipped=self.skipped,
            skipping=self.skipping,
        )

    def full(self, sim):
        if self.stage != "work" or self.phase not in ("Running", "Paused"):
            return False
        self.checkpoint = dict(
            pose=sim.truth.copy(), segment=self.index, lap=self.lap, at=time.time()
        )
        self.halt("Waiting for bucket")
        if self.options.haul:
            a = self.plan["segments"][self.index][0]
            route = [sim.truth[:2], a, *self.plan["hauls"][self.index]]
            self.trip = route[1:]
            self.back = route[-2::-1]
            self.stage = "dispatch"
        return True

    def action(self, op, confirmed, now):
        if op == "mission_pause" and self.running:
            self.halt("Paused")
        elif (
            op == "skip"
            and self.phase == "Paused"
            and self.stage == "work"
            and not self.skipping
            and self.plan["segments"][self.index][2]
        ):
            # No shortcut. Traverse the remainder of the same checked edge dry.
            self.skipping = True
            self.skipped += 1
        elif (
            op == "replace"
            and self.phase == "Waiting for bucket"
            and self.stage in ("station", "work")
        ):
            self.bucket = 0.0
            self.replacements += 1
            if self.stage == "station":
                self.trip = self.back
                self.stage = "return"
            self.phase = "Paused"
        elif (
            op == "dispatch"
            and self.phase == "Waiting for bucket"
            and self.stage == "dispatch"
            and confirmed
        ):
            self.stage = "outbound"
            self.phase = "Running"
            self.tick = now
        elif (
            (op == "execute" and self.phase == "Ready")
            or (op == "mission_resume" and self.phase == "Paused")
        ) and confirmed:
            if self.ground is None:
                self.prepare()
            self.phase = "Running"
            self.tick = now
        else:
            return "Invalid mission transition or missing confirmation"
        return "OK"

    def collect(self, pos):
        """Return the first full crossing, before advancing the simulated pose."""
        hits = self.plan["hits"][self.index]
        opt = self.options
        while self.crossing < len(hits) and hits[self.crossing][0] <= pos + 1e-8:
            crossing, i = hits[self.crossing]
            self.crossing += 1
            old = self.cells[i] in ("1", "2")
            self.cells[i] = "2" if old else "1"
            self.overlap += int(old)
            self.count += int(not old)
            self.ground.history[i] = 2 if old else 1
            amount = self.ground.remove(i, (self.token, self.lap), opt)
            if amount:
                litres = amount * 1000 * opt.efficiency * opt.expansion
                self.total += litres
                self.bucket += litres
                if self.bucket >= self.capacity:
                    return crossing
        return None

    def advance(self, sim, now):
        if not self.running:
            return
        if now - self.tick > 0.5:
            self.error = "Simulation ticker delayed"
            self.halt("Faulted")
            return
        dt = min(0.1, now - self.tick) * sim.scale
        self.tick = now
        if dt <= 0:
            return
        a, b, work, _ = self.plan["segments"][self.index]
        travelling = bool(self.trip)
        if travelling:
            b = self.trip[0]
        work = work and not travelling and not self.skipping
        x, y, h = sim.truth
        length = math.dist([x, y], b)
        angle = math.atan2(b[1] - y, b[0] - x) if length > 1e-8 else h
        delta = math.remainder(angle - h, math.tau)
        r = sim.robot
        self.moving = True
        if abs(delta) > 1e-7:
            if not self.turning:
                self.turns += 1
            self.turning = True
            turn = math.copysign(min(abs(delta), dt * r.turn), delta)
            self.duration += abs(turn) / r.turn
            sim.rotation += abs(turn)
            sim.truth = [x, y, h + turn]
        else:
            self.turning = False
            step = min(length, dt * r.speed)
            full_at = None
            if work:
                along = math.dist(a, [x, y])
                full_at = self.collect(along + step)
                if full_at is not None:
                    step = min(step, max(0.0, full_at - along))
            point = (
                list(b)
                if step == length
                else [x + step * math.cos(angle), y + step * math.sin(angle)]
            )
            self.distance += step
            self.duration += step / r.speed
            sim.distance += step
            sim.truth = [*point, h]
            if work:
                self.work += step
                if self.cut_index != self.index:
                    self.cuts.append([a, point])
                    self.cut_index = self.index
                else:
                    self.cuts[-1][1] = point
                if full_at is not None:
                    self.full(sim)
            if step == length and self.running:
                self.trace.append(point)
                if travelling:
                    self.trip.pop(0)
                    if not self.trip:
                        if self.stage == "outbound":
                            self.stage = "station"
                            self.halt("Waiting for bucket")
                        else:
                            self.stage = "work"
                else:
                    self.index += 1
                    self.crossing = 0
                    self.skipping = False
                    if self.index == len(self.plan["segments"]):
                        self.halt("Completed")
        sim.pose = sim.truth.copy()
        sim.elapsed = self.duration
        sim.trail = (sim.trail + [sim.pose])[-200:]
        sim.sample()
