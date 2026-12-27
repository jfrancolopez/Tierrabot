import asyncio
import secrets
import time
from collections import deque
from typing import Annotated, Literal

from fastapi import WebSocketDisconnect
from pydantic import Field

from .store import Strict

Cm = Annotated[int, Field(ge=2, le=400)]


class Pair(Strict):
    v: Literal[1]
    type: Literal["telemetry"]
    build: Literal["uno-r3-d1"]
    ticket: str
    ranges: list[Cm | None] = Field(min_length=2, max_length=2)
    open: list[bool] = Field(min_length=2, max_length=2)


class LinkFault(Strict):
    v: Literal[1]
    type: Literal["fault"]
    ticket: str
    reason: Literal[
        "USB unavailable", "USB settling", "Serial timeout", "Invalid serial frame"
    ]


class Bench:
    def __init__(self):
        self.connected = None
        self.sample = None
        self.received = None
        self.heartbeat = None
        self.latency = None
        self.sessions = 0
        self.serial_errors = 0
        self.invalid_frames = 0
        self.last_error = None
        self.uptime = None
        self.recoveries = 0
        self.timeline = deque(maxlen=20)
        self.serial = "Unknown"
        self.previous = None
        self.had_pair = False
        self.unchanged = [0, 0]

    def log(self, text):
        self.timeline.appendleft(dict(at=time.time(), text=text))

    def serial_state(self, status):
        if status != self.serial:
            if status == "Online" and self.had_pair:
                self.recoveries += 1
            self.serial = status
            self.log(status)

    def state(self):
        now = time.monotonic()
        age = now - self.received if self.received else None
        live = (
            self.connected
            and self.serial == "Online"
            and age is not None
            and age < 0.65
        )
        return dict(
            connected=now - self.connected if self.connected else None,
            sample=self.sample if live else None,
            unchanged=[bool(live) and n >= 20 for n in self.unchanged],
            age=age,
            serial=self.serial if self.serial != "Online" or live else "Stale",
            heartbeat=self.heartbeat,
            latency=self.latency if self.connected else None,
            reconnects=max(0, self.sessions - 1),
            recoveries=self.recoveries,
            serialErrors=self.serial_errors,
            invalidFrames=self.invalid_frames,
            lastError=self.last_error,
            uptime=int(self.uptime + now - self.connected)
            if self.connected and self.uptime is not None
            else None,
            timeline=list(self.timeline),
        )

    async def stream(self, ws, mode):
        if self.connected:
            await ws.close(4409)
            return
        self.connected = time.monotonic()
        self.uptime = getattr(ws.state, "uptime", None) if mode == "bench" else None
        self.sessions += 1
        self.log("Agent connected")
        self.previous = None
        self.unchanged = [0, 0]
        self.latency = None
        try:
            while True:
                ticket = secrets.token_hex(4)
                start = time.monotonic()
                await ws.send_json(
                    dict(
                        v=1,
                        type="capabilities",
                        mode=mode,
                        read_only=True,
                        ticket=ticket,
                    )
                )
                raw = await asyncio.wait_for(ws.receive_text(), 1)
                if len(raw) > 512:
                    raise ValueError()
                try:
                    pair = Pair.model_validate_json(raw)
                except ValueError:
                    pair = LinkFault.model_validate_json(raw)
                duration = time.monotonic() - start
                if pair.ticket != ticket or duration > 0.45:
                    raise ValueError()
                self.heartbeat = time.time()
                self.latency = round(duration * 1000)
                if isinstance(pair, LinkFault):
                    if pair.reason != "USB settling":
                        self.serial_errors += 1
                        self.last_error = pair.reason
                        if pair.reason == "Invalid serial frame":
                            self.invalid_frames += 1
                    self.serial_state(pair.reason)
                    self.previous = None
                    self.unchanged = [0, 0]
                else:
                    self.serial_state("Online")
                    self.had_pair = True
                    self.sample = dict(**pair.model_dump(), timestamp=self.heartbeat)
                    self.received = time.monotonic()
                    for i, side in enumerate(("Left", "Right")):
                        invalid = pair.ranges[i] is None
                        self.unchanged[i] = (
                            min(20, self.unchanged[i] + 1)
                            if self.previous
                            and not invalid
                            and pair.ranges[i] == self.previous.ranges[i]
                            else 0
                        )
                        if (
                            not self.previous
                            or (self.previous.ranges[i] is None) != invalid
                        ):
                            self.log(
                                side + (" range invalid" if invalid else " range valid")
                            )
                        if not self.previous or self.previous.open[i] != pair.open[i]:
                            self.log(
                                side
                                + (" switch open" if pair.open[i] else " switch closed")
                            )
                    self.previous = pair
                await asyncio.sleep(0.1)
        except (ValueError, TimeoutError, KeyError):
            self.last_error = "Agent timeout or invalid response"
            self.log("Agent timeout or invalid response")
            await ws.close(4400)
        except WebSocketDisconnect:
            pass
        finally:
            self.connected = None
            self.serial = "Unknown"
            self.log("Agent disconnected")
