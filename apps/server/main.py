import asyncio
import copy
import json
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError

from .bench import Bench
from .sim import Sim, profile
from .store import Length, Map, Name, Store, Strict

clock = time.monotonic
origin = os.getenv("ORIGIN", "http://127.0.0.1:8000")
version = os.getenv("TIERRA_VERSION", "local")
site = urlsplit(origin)
if (
    not site.hostname
    or site.username is not None
    or site.path
    or site.query
    or site.fragment
    or (
        site.scheme != "https"
        and not (
            site.scheme == "http" and site.hostname in ("localhost", "127.0.0.1", "::1")
        )
    )
):
    raise ValueError("Use an exact HTTPS origin or loopback HTTP")
mode = os.getenv("MODE", "simulation")
if mode not in ("simulation", "bench", "emulation"):
    raise ValueError("MODE")
data = Path(os.getenv("DATA", "data"))
data.mkdir(mode=0o700, exist_ok=True)


def credential(name):
    path = data / name
    if not path.exists():
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as f:
            print(secrets.token_urlsafe(32), file=f)
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError(f"{name} key must be private")
    key = path.read_text().strip()
    if len(key) < 32:
        raise ValueError(name)
    return key


operator = credential("operator")
robot = credential("robot")
if operator == robot:
    raise ValueError("separate keys required")


def updating():
    return (data / "maintenance").exists()


class Command(Strict):
    v: Literal[1]
    epoch: str
    seq: int = Field(ge=1, le=4294967295)
    ticket: str
    op: Literal[
        "take",
        "release",
        "arm",
        "stop",
        "cancel",
        "motion",
        "renew",
        "event",
        "pickup",
        "save",
        "load",
        "import",
        "mark",
        "undo",
        "align",
        "fault",
    ]
    direction: Literal["forward", "reverse", "left", "right"] = "forward"
    cap: int = Field(default=30, ge=5, le=100)
    ms: int = Field(default=200, ge=50, le=500, multiple_of=10)
    hold: bool = False
    label: (
        Literal[
            "Bucket full",
            "Stuck",
            "Emptied",
            "Pass complete",
            "At reference",
            "Reference detail",
            "Preparation",
            "Undo",
        ]
        | None
    ) = None
    id: str = Field(default="", pattern=r"^[a-zA-Z0-9-]{8,64}$")
    target: str | None = None
    note: str = Field(default="", max_length=300)
    clearance: float | None = Field(default=None, ge=0, le=100)
    name: Name = "Demo"
    width: Length = 5
    height: Length = 6.6
    document: Map | None = None
    kind: Literal["marker", "boundary", "exclusion", "close", "home"] = "marker"
    fault: Literal["normal", "blocked", "slip"] = "normal"


class Control:
    def __init__(self, db):
        self.db = db
        self.maps, self.events = db.load()
        self.doc = dict(
            version=1,
            name="Demo",
            units="m",
            source="demo",
            width=5,
            height=6.6,
            revision=0,
            time=time.time(),
            marks=[],
        )
        self.sim = Sim()
        self.owner = None
        self.armed = False
        self.generation = 0
        self.start = clock()
        self.mission = secrets.token_hex(8)
        self.lap = 1
        self.cycle = 0
        self.valid = [None, None]
        self.sampled = None
        self.observed = None
        self.update(self.start)
        self.last_seen = 0

    def stop(self, disarm=True):
        self.generation += 1
        self.sim.cancel()
        if disarm:
            self.armed = False
            self.sim.pickup = False

    def update(self, now):
        s = self.sim
        if self.owner and now - self.last_seen > 1:
            self.stop()
            self.owner = None
        if s.direction:
            s.advance(now)
        if self.sampled is not s.ranges:
            self.sampled = s.ranges
            self.observed = time.time()
            for i, r in enumerate(s.ranges):
                if r is not None:
                    self.valid[i] = (now, r)

    def snapshot(self, epoch):
        s = self.sim
        return dict(
            driver=self.owner == epoch,
            taken=bool(self.owner),
            armed=self.armed,
            moving=s.direction,
            pose=s.pose,
            truth=s.truth,
            trail=s.trail,
            ranges=s.ranges,
            sampled=self.observed,
            status=["ok" if r is not None else "unavailable" for r in s.ranges],
            units="cm",
            result=s.result,
            last=s.last,
            active=s.active,
            pickup=s.pickup,
            fault=s.fault,
            doc=self.doc,
            names=list(self.maps),
            events=[
                {
                    k: e[k]
                    for k in ("id", "label", "time", "target", "note", "clearance")
                }
                for e in self.events[:15]
            ],
        )

    async def event(self, c, epoch, now):
        s = self.sim
        if not c.id or not c.label:
            return "Missing label or ID"
        if c.label in ("Undo", "Reference detail"):
            match = next((e for e in self.events if e["id"] == c.target), None)
            if (
                not match
                or match["label"] == "Undo"
                or any(
                    e["target"] == c.target and e["label"] == "Undo"
                    for e in self.events
                )
            ):
                return "Invalid target"
            if c.label == "Reference detail" and (
                s.direction or match["label"] != "At reference" or not c.note.strip()
            ):
                return "Stop and name reference"
        samples = [
            None if not v else dict(age=now - v[0], cm=v[1], pose=profile["poses"][i])
            for i, v in enumerate(self.valid)
        ]
        event = dict(
            id=c.id,
            label=c.label,
            time=time.time(),
            elapsed=now - self.start,
            robot="demo",
            role="driver" if epoch == self.owner else "observer",
            mission=self.mission,
            pass_number=self.lap,
            cycle=self.cycle,
            map=self.doc["revision"],
            calibration=profile["calibration"],
            source="simulation",
            note=c.note,
            target=c.target,
            clearance=c.clearance,
            pose=s.pose,
            samples=samples,
            command=copy.copy(s.last),
            active=s.active,
            pickup=s.pickup,
            ranges=s.ranges,
        )
        if not await asyncio.to_thread(self.db.write, "event", event):
            return "Duplicate ignored"
        self.events = [event, *self.events[:49]]
        if c.label == "Emptied":
            self.cycle += 1
            s.active = 0
            s.pickup = False
        if c.label == "Pass complete":
            self.lap += 1
        return "Recorded"

    async def command(self, c, epoch, fresh):
        now = clock()
        self.update(now)
        s = self.sim
        op = c.op
        if op == "stop":
            self.stop()
            return "Stopped"
        urgent = op == "event" and c.label in ("Bucket full", "Stuck")
        if urgent:
            self.stop()
        if not fresh:
            return "Expired"
        if (op in ("take", "arm") or (op == "event" and not self.owner)) and updating():
            return "Maintenance lock"
        if op == "take" and not self.owner and not self.armed:
            self.owner = epoch
            self.last_seen = now
        if self.owner != epoch and not urgent:
            return "Observer"
        if op == "release":
            if self.armed or s.direction:
                return "Disarm first"
            self.stop()
            self.owner = None
        elif op == "arm":
            self.armed = True
        elif op == "cancel":
            self.stop(False)
        elif op in ("motion", "renew"):
            if not self.armed:
                return "Disarmed"
            if op == "renew":
                if not s.direction or not s.hold or c.direction != s.direction:
                    return "Expired"
                s.deadline = now + 0.25
            elif s.direction:
                return "Busy"
            else:
                s.move(now, c.direction, c.cap, c.ms, c.hold)
                s.last.update(epoch=epoch, seq=c.seq)
        elif op == "pickup":
            if not self.armed:
                return "Arm first"
            s.pickup = not s.pickup
        elif op == "event":
            return await self.event(c, epoch, now)
        elif s.direction:
            return "Busy"
        elif op == "fault":
            s.fault = c.fault
        elif op == "save":
            doc = dict(
                self.doc, name=c.name, width=c.width, height=c.height, time=time.time()
            )
            if (c.width, c.height) != (5, 6.6):
                doc["source"] = "manual"
            await asyncio.to_thread(self.db.write, "map", doc)
            self.maps[c.name] = copy.deepcopy(doc)
            if self.owner == epoch:
                self.doc = doc
            return "Saved"
        elif op in ("load", "import"):
            doc = (
                c.document.model_dump()
                if op == "import" and c.document
                else self.maps.get(c.name)
                if op == "load"
                else None
            )
            if not doc:
                return "Invalid map"
            self.stop()
            self.doc = copy.deepcopy(doc)
            if op == "import":
                self.doc["revision"] = 0
                if (doc["width"], doc["height"]) != (5, 6.6):
                    self.doc["source"] = "manual"
        elif op == "align":
            home = next(
                (m for m in reversed(self.doc["marks"]) if m["kind"] == "home"), None
            )
            if not home:
                return "Mark home first"
            s.pose = home["pose"]
            s.trail = [s.pose]
        elif op in ("mark", "undo"):
            marks = self.doc["marks"]
            if op == "undo":
                if marks:
                    marks.pop()
            elif len(marks) >= 100:
                return "Map full"
            else:
                if c.kind == "close":
                    start = max(
                        (i for i, m in enumerate(marks) if m["kind"] == "close"),
                        default=-1,
                    )
                    points = [
                        m
                        for m in marks[start + 1 :]
                        if m["kind"] in ("boundary", "exclusion")
                    ]
                    if (
                        len({tuple(m["pose"][:2]) for m in points}) < 3
                        or len({m["kind"] for m in points}) != 1
                    ):
                        return "Need three vertices of one type"
                marks.append(dict(kind=c.kind, pose=s.pose, time=time.time()))
            self.doc["revision"] = 0
        return "OK"


control = Control(Store(data / "simulation.db")) if mode == "simulation" else None


async def ticker():
    while True:
        if control.owner:
            control.update(clock())
        await asyncio.sleep(0.02)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(ticker()) if control else None
    yield
    if task:
        task.cancel()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
bench = Bench()


@app.get("/health")
async def health():
    locked = updating()
    idle = (
        not (control.owner or control.armed or control.sim.direction)
        if control
        else bench.connected is None
    )
    return {
        "mode": mode,
        "v": 1,
        "maintenance": locked,
        "idle": idle,
        "version": version,
        "armed": bool(control and control.armed),
        "moving": bool(control and control.sim.direction),
        "actuation": False,
    }


async def authenticate(ws, key):
    await ws.accept()
    try:
        msg = await asyncio.wait_for(ws.receive_json(), 5)
        if (
            isinstance(msg, dict)
            and msg.get("type") == "hello"
            and msg.get("v") == 1
            and isinstance(msg.get("key"), str)
            and secrets.compare_digest(msg["key"].encode(), key.encode())
        ):
            return True
    except (ValueError, WebSocketDisconnect, TimeoutError, KeyError):
        pass
    await ws.close(4401)
    return False


@app.websocket("/robot")
async def device(ws: WebSocket):
    if control or "origin" in ws.headers:
        await ws.close()
        return
    if await authenticate(ws, robot):
        if updating():
            await ws.close(4410)
            return
        await bench.stream(ws, mode)


@app.websocket("/ws")
async def browser(ws: WebSocket):
    if ws.headers.get("origin") != origin:
        await ws.close()
        return
    if not await authenticate(ws, operator):
        return
    epoch = secrets.token_hex(12)
    seq = 0
    tickets = {}

    async def publish():
        while True:
            ticket = secrets.token_hex(8)
            tickets[ticket] = (clock(), control.generation if control else 0)
            if len(tickets) > 6:
                tickets.pop(next(iter(tickets)))
            state = control.snapshot(epoch) if control else bench.state()
            await ws.send_json(
                dict(
                    v=1,
                    type="telemetry",
                    version=version,
                    mode=mode,
                    epoch=epoch,
                    ticket=ticket,
                    **state,
                )
            )
            await asyncio.sleep(0.08 if control else 0.15)

    task = asyncio.create_task(publish())
    try:
        while True:
            raw = await asyncio.wait_for(ws.receive_text(), 3)
            if len(raw) > 32768:
                break
            try:
                msg = json.loads(raw)
                if (
                    isinstance(msg, dict)
                    and msg.get("type") == "heartbeat"
                    and msg.get("v") == 1
                    and msg.get("epoch") == epoch
                ):
                    if (
                        control
                        and control.owner == epoch
                        and msg.get("ticket") in tickets
                    ):
                        control.last_seen = clock()
                    continue
                c = Command.model_validate(msg)
                issued, generation = tickets.get(c.ticket, (-1, -1))
                if not control:
                    result = "Read-only BENCH"
                elif c.epoch != epoch or c.seq <= seq:
                    result = "Duplicate or wrong epoch"
                else:
                    seq = c.seq
                    result = await control.command(
                        c,
                        epoch,
                        clock() - issued < 0.32 and generation == control.generation,
                    )
                await ws.send_json(dict(v=1, type="ack", seq=c.seq, result=result))
            except (
                ValidationError,
                ValueError,
                TypeError,
                sqlite3.Error,
                RecursionError,
            ):
                await ws.send_json(
                    dict(v=1, type="fault", result="Rejected or write failed")
                )
    except (WebSocketDisconnect, TimeoutError):
        pass
    finally:
        task.cancel()
        if control and control.owner == epoch:
            control.stop()
            control.owner = None


app.mount("/", StaticFiles(directory="apps/web/dist", html=True))
