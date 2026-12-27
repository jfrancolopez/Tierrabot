"""Linux pseudo-Uno. Exercise the real agent through a PTY, never a USB port."""

import asyncio
import os
import pty
import tty
from contextlib import suppress

from robot.agent.agent import decode, frame, run


class Fixture:
    def __init__(self):
        self.master, self.slave = pty.openpty()
        tty.setraw(self.slave)
        self.device = os.ttyname(self.slave)
        self.behavior = "ok"
        self.buf = b""
        self.tick = 0
        self.loop = asyncio.get_running_loop()
        self.loop.add_reader(self.master, self.receive)

    def receive(self):
        self.buf += os.read(self.master, 128)
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            op, ticket = decode(line + b"\n").split(",")
            assert op == "R1"
            if self.behavior == "silent":
                continue
            if self.behavior == "replay":
                ticket = "deadbeef"
            values = "30,-1,1,0" if self.behavior == "fault" else "30,60,0,0"
            if self.behavior == "frozen":
                self.tick += 1
                values = f"30,{60 + self.tick % 2},0,0"
            reply = frame(f"T1,{ticket},uno-r3-d1,{values}")
            os.write(self.master, b"bad\n" if self.behavior == "bad" else reply)

    def close(self):
        self.loop.remove_reader(self.master)
        os.close(self.master)
        os.close(self.slave)


async def main():
    import uvicorn

    port = int(os.getenv("HOST_PORT", "8000"))
    os.environ.update(MODE="emulation", ORIGIN=f"http://127.0.0.1:{port}")
    from apps.server.main import app, robot

    fixture = Fixture()
    task = asyncio.create_task(
        run(f"ws://127.0.0.1:{port}/robot", fixture.device, robot, True)
    )
    try:
        await uvicorn.Server(uvicorn.Config(app, port=port, ws_max_size=32768)).serve()
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        fixture.close()


if __name__ == "__main__":
    asyncio.run(main())
