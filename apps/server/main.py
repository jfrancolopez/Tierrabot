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
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError

from .bench import Bench
from .mission import Mission
from .mission_config import Definition, Design, Options
from .scenario import PlacementDraft, Robot, Scenario
from .sim import Sim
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
        "configure",
        "select",
        "reset",
        "restart",
        "trail",
        "pause",
        "resume",
        "speed",
        "plan",
        "choose_route",
        "analyze",
        "execute",
        "mission_pause",
        "mission_resume",
        "dispatch",
        "replace",
        "skip",
        "cancel_mission",
        "save_mission",
        "load_mission",
        "import_mission",
        "discard_plan",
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
            "Soft dirt",
            "Hard soil",
            "Excessive wheel slip",
            "Obstacle encountered",
            "Wall reached",
            "Area completed",
            "Missed area",
            "Collection station",
            "Reference correction",
            "Correction",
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
    scene: Scenario | None = None
    draft: PlacementDraft | None = None
    designs: list[Design] = Field(default=[], max_length=5)
    save_profile: bool = False
    scale: float = 1
    options: Options | None = None
    candidate: int | None = Field(default=None, ge=0, le=15)
    definition: Definition | None = None
    token: str = Field(default="", max_length=32)
    confirmed: bool = False


class Control:
    def __init__(self, db):
        self.db = db
        self.maps, self.events = db.load()
        demo = Scenario()
        empty = Scenario(name="Empty crawlspace", shapes=[])
        self.scenes = {demo.name: demo, empty.name: empty}
        self.robots = {demo.robot.name: demo.robot}
        scenes, robots = db.library()
        selected = demo
        for name, body, active in scenes:
            self.scenes[name] = Scenario.model_validate_json(body)
            if active:
                selected = self.scenes[name]
        self.robots.update(
            {name: Robot.model_validate_json(body) for name, body in robots.items()}
        )
        self.revision = 0
        self.run = 0
        self.configuring = False
        self.doc = dict(
            version=1,
            name=selected.name,
            units="m",
            source="demo",
            width=selected.width,
            height=selected.height,
            revision=0,
            time=time.time(),
            marks=[],
        )
        self.sim = Sim(selected)
        self.flight = Mission(selected)
        self.saved = db.missions()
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
        if disarm and (self.flight.occupied or self.flight.phase == "Ready"):
            self.flight.halt("Interrupted")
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
        if self.flight.running:
            self.flight.advance(s, now)
            if not self.flight.running:
                self.generation += 1
        if self.sampled is not s.ranges:
            self.sampled = s.ranges
            self.observed = time.time()
            for i, r in enumerate(s.ranges):
                if r is not None:
                    self.valid[i] = (now, r)

    def snapshot(self, epoch, revision=None, compact=False):
        s = self.sim
        result = dict(
            driver=self.owner == epoch,
            taken=bool(self.owner),
            armed=self.armed,
            moving="mission" if self.flight.running else s.direction,
            phase=self.flight.phase,
            pose=s.pose,
            truth=s.truth,
            run=self.run,
            scale=s.scale,
            paused=s.paused,
            elapsed=s.elapsed,
            distance=s.distance,
            rotation=s.rotation,
            area=min(s.scene.width * s.scene.height, len(s.covered) * s.cell**2),
            ranges=s.ranges,
            sampled=self.observed,
            rangeFresh=self.observed is not None
            and 0 <= time.time() - self.observed < 1,
            status=["ok" if r is not None else "unavailable" for r in s.ranges],
            units="cm",
            result=s.result,
            active=s.active,
            pickup=s.pickup,
            fault=s.fault,
        )
        if not compact:
            result.update(trail=s.trail, last=s.last)
        if revision == self.revision:
            return result
        result.update(
            scene=s.scene.model_dump(),
            scenes=list(self.scenes),
            robots=[r.model_dump() for r in self.robots.values()],
            defaults=Scenario().model_dump(),
            doc=self.doc,
            names=list(self.maps),
            events=[
                {
                    k: e[k]
                    for k in (
                        "id",
                        "label",
                        "time",
                        "target",
                        "note",
                        "clearance",
                        "pose",
                        "mission",
                        "pass_number",
                        "scenario",
                    )
                    if k in e
                }
                for e in self.events[:15]
            ],
        )
        return result

    def reset(self, scene, restart):
        self.stop()
        previous = self.sim
        self.sim = Sim(scene)
        self.flight = Mission(scene, self.flight.options if not restart else None)
        if not restart:
            self.sim.scale = previous.scale
            self.sim.fault = previous.fault
            self.sim.paused = previous.paused
        if scene.name != previous.scene.name:
            self.doc = dict(
                version=1,
                name=scene.name,
                source="demo",
                units="m",
                marks=[],
                width=scene.width,
                height=scene.height,
                revision=0,
                time=time.time(),
            )
        elif (scene.width, scene.height) != (
            previous.scene.width,
            previous.scene.height,
        ):
            self.doc.update(width=scene.width, height=scene.height, revision=0)
        self.start = clock()
        self.valid = [None, None]
        self.mission = secrets.token_hex(8)
        self.lap, self.cycle = 1, 0
        self.run += 1
        self.revision += 1
        self.update(self.start)

    async def event(self, c, epoch, now):
        s = self.sim
        if not c.id or not c.label:
            return "Missing label or ID"
        if c.label == "Correction" and (
            not c.note.strip() or not any(e["id"] == c.target for e in self.events)
        ):
            return "Choose an event and enter a correction"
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
            None
            if not v
            else dict(age=now - v[0], cm=v[1], pose=s.robot.sensors[i].model_dump())
            for i, v in enumerate(self.valid)
        ]
        event = dict(
            id=c.id,
            label=c.label,
            time=time.time(),
            elapsed=now - self.start,
            robot=s.robot.name,
            role="driver" if epoch == self.owner else "observer",
            mission=self.mission,
            pass_number=self.flight.lap or self.lap,
            settings=self.flight.options.model_dump(),
            progress=self.flight.index,
            cycle=self.cycle,
            map=self.doc["revision"],
            calibration=s.robot.model_dump(),
            scenario=s.scene.name,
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
        self.revision += 1
        if c.label == "Emptied":
            self.cycle += 1
            s.active = 0
            s.pickup = False
        if c.label == "Pass complete":
            self.lap += 1
        return "Recorded"

    async def mission_command(self, c, now):
        m = self.flight
        s = self.sim
        if c.op == "cancel_mission":
            self.stop()
            m.halt("Cancelled")
            return "Cancelled"
        if self.armed or s.direction or updating():
            return "Disarm and stop before planning"
        if c.op == "analyze":
            if m.occupied or not c.draft or not c.options or not c.id:
                return "Stop and check analysis inputs"
            m.analyze(
                dict(
                    id=c.id,
                    draft=c.draft.model_dump(),
                    options=c.options.model_dump(),
                    designs=[d.model_dump() for d in c.designs],
                )
            )
            return "Analyzing"
        if c.op == "save_mission":
            if m.running or not c.name.strip() or not c.options:
                return "Stop and name the mission"
            if len(self.saved) >= 64 and c.name not in self.saved:
                return "Library full"
            body = Definition(scene=s.scene, options=c.options).model_dump_json()
            await asyncio.to_thread(self.db.save_mission, c.name, body)
            self.saved[c.name] = body
            m.serial += 1
            return "Mission saved"
        if c.op in ("load_mission", "import_mission"):
            if m.occupied or not c.confirmed:
                return "Cancel mission before loading"
            d = (
                c.definition
                if c.op == "import_mission"
                else Definition.model_validate_json(self.saved[c.name])
                if c.name in self.saved
                else None
            )
            if not d:
                return "Unknown mission"
            self.reset(d.scene, True)
            self.flight = Mission(d.scene, d.options)
            return "Loaded draft · regenerate to run"
        if c.op == "choose_route":
            if (
                m.phase != "Ready"
                or c.token != m.token
                or c.candidate is None
                or c.candidate >= len(m.plan["routes"])
                or s.paused
            ):
                return "Stale or unavailable route"
            selection = m.plan["routes"][c.candidate]
            self.flight = Mission(s.scene, m.options)
            self.flight.ground = m.ground
            self.mission = self.flight.token
            self.flight.generate(s.scene, s.truth.copy(), m.cuts, selection)
            return "Planning"
        if c.op in ("plan", "discard_plan"):
            if m.occupied:
                return "Cancel current job first"
            if not c.options:
                return "Missing options"
            if s.paused or s.fault != "normal" or s.robot.slip or s.pose != s.truth:
                return "Restart in normal simulation without slip"
            previous = (
                m.cuts
                if (c.options.width, c.options.offset)
                == (m.options.width, m.options.offset)
                else []
            )
            self.flight = Mission(s.scene, c.options)
            if (m.options.terrain, m.options.boundary, m.options.restricted) == (
                c.options.terrain,
                c.options.boundary,
                c.options.restricted,
            ):
                self.flight.ground = m.ground
            else:
                previous = []
            self.mission = self.flight.token
            if c.op == "plan":
                self.flight.generate(s.scene, s.truth.copy(), previous[-1600:])
                return "Planning"
            self.flight.cuts = previous
            return "Draft"
        if c.token != m.token:
            return "Stale mission"
        result = m.action(c.op, c.confirmed, now)
        if result == "OK":
            self.generation += 1
        return result

    async def command(self, c, epoch, fresh):
        now = clock()
        self.update(now)
        s = self.sim
        op = c.op
        if op == "stop":
            self.stop()
            return "Stopped"
        m = self.flight
        urgent = op == "event" and c.label in (
            "Bucket full",
            "Stuck",
            "Obstacle encountered",
            "Wall reached",
        )
        if urgent and c.label == "Bucket full" and m.full(s):
            self.generation += 1
        elif urgent:
            self.stop()
        if op == "cancel" and self.owner == epoch:
            if m.running:
                m.halt("Paused")
            self.stop(False)
            return "OK"
        if not fresh:
            return "Expired"
        if self.configuring and not urgent:
            return "Saving configuration"
        if (op in ("take", "arm") or (op == "event" and not self.owner)) and updating():
            return "Maintenance lock"
        if op == "take" and not self.owner and not self.armed:
            self.owner = epoch
            self.last_seen = now
        if self.owner != epoch and not urgent:
            return "Observer"
        if op in (
            "plan",
            "choose_route",
            "analyze",
            "execute",
            "mission_pause",
            "mission_resume",
            "replace",
            "dispatch",
            "skip",
            "cancel_mission",
            "save_mission",
            "load_mission",
            "import_mission",
            "discard_plan",
        ):
            return await self.mission_command(c, now)
        if m.occupied and op not in ("event", "take", "release", "pause"):
            return "Mission active · cancel first"
        if (
            op in ("motion", "align", "load", "import", "fault", "undo", "mark")
            and m.plan
        ):
            self.flight = Mission(s.scene, m.options)
            self.flight.cuts = m.cuts
            self.flight.ground = m.ground
        if op == "release":
            if self.armed or s.direction:
                return "Disarm first"
            self.stop()
            self.owner = None
        elif op == "arm":
            if s.paused:
                return "Resume first"
            self.armed = True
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
        elif op == "pause":
            if m.running:
                m.halt("Paused")
                self.generation += 1
                return "Paused"
            self.stop()
            s.paused = True
        elif s.direction:
            return "Busy"
        elif op in (
            "configure",
            "select",
            "reset",
            "restart",
            "trail",
            "speed",
            "resume",
        ):
            if self.armed or updating():
                return "Disarm first or check maintenance"
            if op == "resume":
                s.paused = False
            elif op == "speed":
                if c.scale not in (0.25, 0.5, 1, 2, 5):
                    return "Invalid speed"
                s.scale = c.scale
            elif op == "trail":
                s.trail = [s.pose]
                self.run += 1
            elif op in ("reset", "restart"):
                self.reset(s.scene, op == "restart")
            else:
                scene = c.scene if op == "configure" else self.scenes.get(c.name)
                if not scene:
                    return "Unknown scenario"
                if (scene.name not in self.scenes and len(self.scenes) >= 64) or (
                    c.save_profile
                    and scene.robot.name not in self.robots
                    and len(self.robots) >= 16
                ):
                    return "Library full"
                self.configuring = True
                try:
                    await asyncio.to_thread(self.db.configure, scene, c.save_profile)
                    self.scenes[scene.name] = scene
                    if c.save_profile:
                        self.robots[scene.robot.name] = scene.robot
                    self.reset(scene, True)
                    if c.options:
                        self.flight = Mission(scene, c.options)
                finally:
                    self.configuring = False
                return "Scenario ready"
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
            self.revision += 1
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
            self.revision += 1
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
            self.run += 1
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
            self.revision += 1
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
        not (
            control.owner
            or control.armed
            or control.sim.direction
            or control.flight.occupied
            or control.configuring
        )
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
        "moving": bool(control and (control.sim.direction or control.flight.running)),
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
            uptime = msg.get("uptime")
            if type(uptime) is int and 0 <= uptime <= 2**32:
                ws.state.uptime = uptime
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
    studio = False

    async def publish():
        revision = None
        sent = None
        heat = 0.0
        compact = ws.query_params.get("compact") == "1"
        while True:
            ticket = secrets.token_hex(8)
            tickets[ticket] = (clock(), control.generation if control else 0)
            if len(tickets) > 6:
                tickets.pop(next(iter(tickets)))
            state = (
                control.snapshot(epoch, revision, compact) if control else bench.state()
            )
            if compact and control:
                revision = control.revision
            if control and studio:
                m = control.flight
                state["mission"] = m.stats()
                if sent != (m.token, m.serial):
                    sent = (m.token, m.serial)
                    state.update(
                        plan=m.public(),
                        options=m.options.model_dump(),
                        missionNames=list(control.saved),
                        analysis=m.analysis,
                    )
                    heat = 0
                if clock() >= heat:
                    if m.ground and m.plan:
                        state.update(
                            depth=m.ground.depth.decode(), cut=m.ground.cut.decode()
                        )
                    state.update(
                        heat="".join(m.cells), executed=m.trace[-1800:], trip=m.trip
                    )
                    heat = clock() + 0.4
            else:
                sent = None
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
            await asyncio.sleep(0.1 if control else 0.15)

    task = asyncio.create_task(publish())
    try:
        while True:
            raw = await asyncio.wait_for(ws.receive_text(), 3)
            if len(raw) > 32768:
                break
            reply_seq = None
            try:
                msg = json.loads(raw)
                if (
                    isinstance(msg, dict)
                    and type(msg.get("seq")) is int
                    and 0 < msg["seq"] <= 2**53 - 1
                ):
                    reply_seq = msg["seq"]
                if (
                    isinstance(msg, dict)
                    and msg.get("type") == "heartbeat"
                    and msg.get("v") == 1
                    and msg.get("epoch") == epoch
                ):
                    studio = msg.get("studio") is True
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
            except ValidationError as exc:
                message = "Rejected or write failed"
                if isinstance(msg, dict) and msg.get("op") in (
                    "configure",
                    "plan",
                    "save_mission",
                    "import_mission",
                ):
                    error = exc.errors(include_input=False)[0]
                    message = f"{'.'.join(map(str, error['loc']))}: {error['msg']}"
                await ws.send_json(
                    dict(v=1, type="fault", seq=reply_seq, result=message)
                )
            except (
                ValueError,
                TypeError,
                sqlite3.Error,
                RecursionError,
            ):
                await ws.send_json(
                    dict(
                        v=1,
                        type="fault",
                        seq=reply_seq,
                        result="Rejected or write failed",
                    )
                )
    except (WebSocketDisconnect, TimeoutError):
        pass
    finally:
        task.cancel()
        if control and control.owner == epoch:
            control.stop()
            control.owner = None


@app.get("/drive")
@app.get("/studio")
@app.get("/settings")
@app.get("/diagnostics")
async def interface():
    return FileResponse(
        "apps/web/dist/index.html", headers={"Cache-Control": "no-cache"}
    )


app.mount("/", StaticFiles(directory="apps/web/dist", html=True))
