import asyncio
import json
import re
from contextlib import suppress
from pathlib import Path

import pytest
from playwright.async_api import async_playwright, expect
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.sync.client import connect

from robot.agent.agent import decode, frame, run

from .conftest import serving
from .emulate import Fixture
from .test_sim import Client


def test_wiring():
    pins = json.loads(Path("protocol/uno.json").read_text())
    code = Path("robot/firmware/src/main.cpp").read_text()
    bench = Path("docs/hardware/01-bench.md").read_text()
    used = []
    for name in ("trig", "echo", "bumper", "left", "right"):
        actual = re.search(rf"{name}\[\] = \{{([^}}]+)\}}", code)[1]
        assert actual.split(", ") == list(map(str, pins[name]))
        used += pins[name]
    used += pins["serial"] + pins["spare"]
    assert len(set(used)) == len(used) == 20
    for k in ("trig", "echo"):
        a, b = pins[k]
        assert f"| {k.upper()} | D{a} | D{b} |" in bench
    for side in ("left", "right"):
        a, b, en = pins[side]
        assert f"D{a} / D{b} | {side.title()} RPWM / LPWM" in bench
        assert f"D{en} | {side.title()} board" in bench
    for side, pin in zip(("left", "right"), pins["bumper"]):
        assert f"{side} nc to {pin.lower()}" in bench.lower()
    import xml.etree.ElementTree as ET

    svg = ET.parse("docs/hardware/bench.svg")
    labels = [n.text for n in svg.iter("{http://www.w3.org/2000/svg}text")]
    guide = Path("docs/hardware/00-assembly.md").read_text()
    for i in range(2):
        for key in ["trig", "echo"]:
            pin = f"D{pins[key][i]}"
            assert pin in guide and labels[labels.index(pin) + 1] == key.upper()
        assert pins["bumper"][i] in guide and pins["bumper"][i] in labels


def test_serial():
    assert frame("123456789") == b"123456789*29B1\n"
    for raw in [b"T1,bad*1234\n", b"\xff", frame("a" * 70)]:
        with pytest.raises(ValueError):
            decode(raw)


def test_native_firmware(tmp_path):
    import subprocess

    exe = tmp_path / "diagnostic"
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-Itests/native",
            "-DARDUINO_AVR_UNO",
            "-DTIERRA_DIAGNOSTIC",
            "tests/native/firmware.cpp",
            "-o",
            exe,
        ],
        check=True,
    )
    bad = (
        b"R1,11111111*BAD!\n" + frame("arm") + frame("motion") + frame("R1," + "a" * 80)
    )
    out = subprocess.check_output([exe], input=bad + frame("R1,abcd1234"))
    assert out == frame("T1,abcd1234,uno-r3-d1,30,-1,0,1")


def test_modes(server, tmp_path):
    with pytest.raises(InvalidStatus):
        connect(server[0].replace("http", "ws") + "/robot")
    with serving(tmp_path, "bench") as bench:
        a = Client(bench)
        assert a.s["sample"] is None and a.s["mode"] == "bench"
        for op in (
            "arm",
            "take",
            "motion",
            "renew",
            "configure",
            "reset",
            "restart",
            "pause",
            "speed",
            "trail",
            "execute",
            "plan",
            "mission_resume",
            "dispatch",
            "skip",
            "load_mission",
        ):
            assert a.send(op) == "Read-only BENCH"
        a.ws.close()
        with connect(bench[0].replace("http", "ws") + "/robot") as ws:
            ws.send(json.dumps({"v": 1, "type": "hello", "key": bench[1]}))
            with pytest.raises(ConnectionClosed):
                ws.recv(timeout=1)


async def dashboard(server, key):
    fixture = Fixture()
    url = server[0].replace("http", "ws") + "/robot"
    task = asyncio.create_task(run(url, fixture.device, key, True))
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            p = await browser.new_page(
                viewport={"width": 390, "height": 844}, has_touch=True
            )
            await p.goto(server[0])
            await p.get_by_label("Access key").fill(server[1])
            await p.get_by_text("Connect", exact=True).click()
            live = p.locator(".diagnostics b").filter(has_text="60 cm")
            stale = p.get_by_text("Stale / unavailable")
            await expect(live).to_be_visible()
            await expect(p.get_by_text("SIMULATION · Synthetic PTY")).to_be_visible()
            await p.get_by_text("Capture left").tap()
            await expect(p.get_by_text("Δ 0 cm", exact=False)).to_be_visible()
            await p.get_by_text("Clear captures").tap()
            fixture.behavior = "frozen"
            await expect(
                p.get_by_text("Range unchanged", exact=False).first
            ).to_be_visible(timeout=6500)
            assert await p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            await expect(p.get_by_text("Arm", exact=True)).to_have_count(0)
            fixture.behavior = "fault"
            await expect(p.get_by_text("Timeout / invalid")).to_be_visible()
            await expect(p.get_by_text("FAULT · open")).to_be_visible()
            for behavior in ("bad", "silent", "replay"):
                fixture.behavior = behavior
                await expect(stale).to_be_visible()
                await expect(live).not_to_be_visible()
                await expect(
                    p.locator("dd").filter(
                        has_text="Serial timeout"
                        if behavior == "silent"
                        else "Invalid serial frame"
                    )
                ).to_be_visible()
                fixture.behavior = "ok"
                await expect(live).to_be_visible()
            task.cancel()
            await expect(stale).to_be_visible()
            await expect(p.locator("dd").filter(has_text="Offline")).to_be_visible()
            with suppress(asyncio.CancelledError):
                await task
            task = asyncio.create_task(run(url, fixture.device, key, True))
            await expect(live).to_be_visible()
            await expect(
                p.locator("dt", has_text="Agent reconnects").locator("+ dd")
            ).to_have_text("1")
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            await expect(stale).to_be_visible()
            from websockets.asyncio.client import connect as open_agent

            async with open_agent(url, proxy=None) as fake:
                await fake.send(json.dumps(dict(type="hello", v=1, key=key)))
                poll = json.loads(await fake.recv())
                assert poll["mode"] == "emulation" and poll["read_only"]
                await fake.send(
                    json.dumps(
                        dict(
                            v=1,
                            type="telemetry",
                            ticket=poll["ticket"],
                            ranges=[-100, 99],
                        )
                    )
                )
                with pytest.raises(ConnectionClosed):
                    await fake.recv()
            await expect(
                p.get_by_text("Last error · Agent timeout or invalid response")
            ).to_be_visible()
            fixture.close()
            fixture = Fixture()
            task = asyncio.create_task(run(url, fixture.device, key, True))
            await expect(live).to_be_visible()
            await browser.close()
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        fixture.close()


def test_pty_dashboard(tmp_path):
    with serving(tmp_path, "emulation") as server:
        asyncio.run(dashboard(server, (tmp_path / "robot").read_text().strip()))


def test_serial_absent_then_replug(tmp_path):
    from robot.agent.agent import Reader

    async def check():
        device = tmp_path / "serial"
        reader = Reader(str(device), True)
        assert reader.sample("00000001")["reason"] == "USB unavailable"
        for _ in range(2):
            fixture = Fixture()
            device.symlink_to(fixture.device)
            reader.retry = 0
            try:
                assert (await asyncio.to_thread(reader.sample, "00000002"))[
                    "ranges"
                ] == [30, 60]
            finally:
                fixture.close()
                device.unlink()
            assert reader.sample("00000003")["reason"] == "USB unavailable"

    asyncio.run(check())


def test_stale_pair_then_rejected_late_reply(tmp_path):
    import time

    with serving(tmp_path, "bench") as server:
        with connect(server[0].replace("http", "ws") + "/robot") as device:
            device.send(
                json.dumps(
                    dict(
                        type="hello", v=1, key=(tmp_path / "robot").read_text().strip()
                    )
                )
            )
            pair = dict(
                v=1,
                type="telemetry",
                build="uno-r3-d1",
                ranges=[32, 40],
                open=[False, False],
            )

            def ticket():
                return json.loads(device.recv(timeout=2))["ticket"]

            device.send(json.dumps(dict(**pair, ticket=ticket())))
            next_ticket = ticket()
            a = Client(server)
            assert a.s["sample"]
            time.sleep(0.62)
            device.send(json.dumps(dict(**pair, ticket=next_ticket)))
            with pytest.raises(ConnectionClosed):
                device.recv(timeout=2)
            for _ in range(10):
                if a.read()["connected"] is None:
                    break
            assert a.s["connected"] is None and not a.s["sample"] and a.s["age"] > 0.65
            a.ws.close()


def test_trusted_wss(tmp_path):
    with serving(tmp_path, "bench", tls=True) as (url, operator):
        asyncio.run(asyncio.wait_for(trusted_wss(tmp_path, url, operator), 10))


async def trusted_wss(tmp_path, url, operator):
    import ssl

    from websockets.asyncio.client import connect as dial

    base = url.replace("https:", "wss:")
    with pytest.raises(ssl.SSLCertVerificationError):
        async with dial(base + "/robot", proxy=None):
            pytest.fail("Unexpected trust")
    ctx = ssl.create_default_context(cafile=str(tmp_path / "cert.pem"))
    async with (
        dial(base + "/robot", ssl=ctx, proxy=None) as device,
        dial(base + "/ws", ssl=ctx, origin=url, proxy=None) as web,
    ):
        await device.send(
            json.dumps(
                dict(v=1, type="hello", key=(tmp_path / "robot").read_text().strip())
            )
        )
        msg = json.loads(await device.recv())
        assert msg["read_only"] and msg["mode"] == "bench"
        await device.send(
            json.dumps(
                dict(
                    v=1,
                    type="telemetry",
                    ticket=msg["ticket"],
                    ranges=[32, None],
                    open=[False, True],
                    build="uno-r3-d1",
                )
            )
        )
        # The next poll proves that the server committed the previous pair.
        await device.recv()
        await web.send(json.dumps(dict(v=1, type="hello", key=operator)))
        assert json.loads(await web.recv())["sample"]["ranges"] == [32, None]
        await device.send(json.dumps(dict(v=1, type="arm")))
        with pytest.raises(ConnectionClosed):
            await device.recv()
