"""Diagnostic polls only. No arbitrary serial forwarding."""

import argparse
import asyncio
import binascii
import json
import logging
import re
import termios
import time
from pathlib import Path
from urllib.parse import urlsplit

import serial
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException


def frame(body):
    raw = body.encode("ascii")
    return raw + b"*%04X\n" % binascii.crc_hqx(raw, 0xFFFF)


def decode(raw):
    body = raw.partition(b"*")[0].decode("ascii")
    if len(raw) > 64 or raw != frame(body):
        raise ValueError("bad checksum")
    return body


def poll(port, ticket):
    if not re.fullmatch("[a-f0-9]{8}", ticket):
        raise ValueError("ticket")
    port.reset_input_buffer()
    port.write(frame("R1," + ticket))
    raw = port.read_until(b"\n", 64)
    if not raw:
        raise TimeoutError()
    kind, echo, build, l, r, a, b = decode(raw).split(",")
    if kind != "T1" or echo != ticket or build != "uno-r3-d1":
        raise ValueError("identity")

    def cm(s):
        if s == "-1":
            return None
        if not s.isdecimal() or not 2 <= int(s) <= 400:
            raise ValueError("range")
        return int(s)

    if a not in ("0", "1") or b not in ("0", "1"):
        raise ValueError("switch")
    return dict(
        v=1,
        type="telemetry",
        ticket=ticket,
        build=build,
        ranges=[cm(l), cm(r)],
        open=[a == "1", b == "1"],
    )


class Reader:
    """Keep authenticated agent online during serial loss; allow Uno boot after DTR."""

    def __init__(self, device, emulate):
        self.device = device
        self.emulate = emulate
        self.port = None
        self.ready = 0
        self.retry = 0

    def close(self):
        if self.port:
            self.port.close()
            self.port = None

    def sample(self, ticket):
        fault = dict(v=1, type="fault", ticket=ticket)
        try:
            if not self.port:
                if time.monotonic() < self.retry:
                    return dict(**fault, reason="USB unavailable")
                self.port = serial.Serial(
                    self.device,
                    115200,
                    timeout=0.30,
                    write_timeout=0.05,
                    exclusive=True,
                )
                self.ready = time.monotonic() + (0 if self.emulate else 2)
            if time.monotonic() < self.ready:
                return dict(**fault, reason="USB settling")
            return poll(self.port, ticket)
        except TimeoutError:
            return dict(**fault, reason="Serial timeout")
        except ValueError:
            return dict(**fault, reason="Invalid serial frame")
        except (OSError, termios.error):
            self.close()
            self.retry = time.monotonic() + 1
            return dict(**fault, reason="USB unavailable")


async def run(url, device, key, emulate=False):
    u = urlsplit(url)
    if u.path != "/robot" or u.query or u.fragment or u.username or not u.hostname:
        raise ValueError("robot URL")
    if emulate:
        if (
            u.scheme != "ws"
            or u.hostname != "127.0.0.1"
            or not str(device).startswith("/dev/pts/")
        ):
            raise ValueError("local PTY only")
    elif (
        u.scheme != "wss"
        or not re.fullmatch(r"/dev/serial/by-(id|path)/[^/]+", str(device))
        or Path(device).name in ("..", ".")
    ):
        raise ValueError("WSS and explicit stable device required")
    reader = Reader(device, emulate)
    try:
        while True:
            try:
                async with connect(
                    url, max_size=512, proxy=None, open_timeout=5, close_timeout=1
                ) as ws:
                    hello = dict(v=1, type="hello", key=key)
                    if not emulate:
                        hello["uptime"] = int(time.clock_gettime(time.CLOCK_BOOTTIME))
                    await ws.send(json.dumps(hello))
                    while True:
                        msg = json.loads(await asyncio.wait_for(ws.recv(), 2))
                        expected = dict(
                            v=1,
                            type="capabilities",
                            read_only=True,
                            mode="emulation" if emulate else "bench",
                            ticket=msg["ticket"],
                        )
                        if msg != expected or not re.fullmatch(
                            "[a-f0-9]{8}", msg["ticket"]
                        ):
                            raise ValueError("not diagnostic")
                        pair = await asyncio.to_thread(reader.sample, msg["ticket"])
                        await ws.send(json.dumps(pair))
            except (OSError, ValueError, KeyError, TypeError, WebSocketException) as e:
                logging.warning("Diagnostic link down (%s); retrying", type(e).__name__)
                await asyncio.sleep(1)
    finally:
        reader.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--device", required=True)
    parser.add_argument("--key", required=True, type=Path)
    args = parser.parse_args()
    if args.key.stat().st_mode & 0o077:
        parser.error("key must be private")
    asyncio.run(run(args.url, args.device, args.key.read_text().strip()))
