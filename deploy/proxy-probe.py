"""Run inside the ephemeral Compose server against a real loopback Caddy."""

import asyncio
import json
import ssl
import urllib.request
from pathlib import Path

from websockets.asyncio.client import connect

ctx = ssl.create_default_context(cafile="/app/data/test-ca.crt")
origin = "https://localhost:8443"
with urllib.request.urlopen(origin + "/health", context=ctx, timeout=3) as response:
    assert json.load(response)["mode"] == "bench"
    assert response.headers["X-Frame-Options"] == "DENY"


async def probe():
    for path, key, extra in [
        ("/ws", "operator", {"origin": origin}),
        ("/robot", "robot", {}),
    ]:
        async with connect(
            "wss://localhost:8443" + path, ssl=ctx, proxy=None, **extra
        ) as ws:
            await ws.send(
                json.dumps(
                    {
                        "v": 1,
                        "type": "hello",
                        "key": Path("data", key).read_text().strip(),
                    }
                )
            )
            msg = json.loads(await asyncio.wait_for(ws.recv(), 3))
            assert msg["mode"] == "bench"
            if key == "robot":
                assert msg["read_only"] is True
            else:
                assert msg["sample"] is None


asyncio.run(probe())
