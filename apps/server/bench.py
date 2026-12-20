import asyncio
import secrets
import time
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


class Bench:
    def __init__(self):
        self.connected = None
        self.sample = None
        self.received = None

    def state(self):
        now = time.monotonic()
        age = now - self.received if self.received else None
        live = self.connected and age is not None and age < 0.65
        return dict(
            connected=now - self.connected if self.connected else None,
            sample=self.sample if live else None,
            age=age,
        )

    async def stream(self, ws, mode):
        if self.connected:
            await ws.close(4409)
            return
        self.connected = time.monotonic()
        self.sample = self.received = None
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
                pair = Pair.model_validate_json(raw)
                if pair.ticket != ticket or time.monotonic() - start > 0.45:
                    raise ValueError()
                self.sample = dict(**pair.model_dump(), timestamp=time.time())
                self.received = time.monotonic()
                await asyncio.sleep(0.1)
        except (ValueError, TimeoutError, KeyError):
            await ws.close(4400)
        except WebSocketDisconnect:
            pass
        finally:
            self.connected = None
