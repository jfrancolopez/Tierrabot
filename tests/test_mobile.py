"""Synthetic controller checks. No production sessions or recordings."""

import gzip
import json
import struct
import time
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

from .conftest import capture, measure, serving
from .test_operator import audit, monitor
from .test_sim import Client
from .test_web import login


def test_rejected_inputs_release_queue_slots(server):
    client = Client(server)
    assert client.send("take") == "OK"
    for seq in range(2, 36):
        client.ws.send(
            json.dumps(
                dict(
                    v=1,
                    epoch=client.s["epoch"],
                    ticket=client.s["ticket"],
                    seq=seq,
                    op="motion",
                    cap=-1,
                )
            )
        )
        fault = client.read("fault")
        assert fault["seq"] == seq and fault["type"] == "fault"
    assert not client.read()["armed"]
    client.ws.close()


def test_browser_restart(tmp_path):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        p = browser.new_page()
        with serving(tmp_path) as server:
            login(p, (server[0] + "/drive", server[1]))
            p.get_by_text("Take control", exact=True).click()
            p.get_by_text("Arm", exact=True).click()
            expect(p.get_by_label("forward", exact=True)).to_be_enabled()
            p.keyboard.down("w")
            expect(p.locator(".console small")).to_have_text("forward")
        expect(p.get_by_label("Access key")).to_be_visible()
        p.keyboard.up("w")
        with serving(tmp_path) as restarted:
            login(p, (restarted[0] + "/drive", restarted[1]))
            expect(p.get_by_text("Take control", exact=True)).to_be_enabled()
            expect(p.get_by_text("Arm", exact=True)).to_be_disabled()
            expect(p.locator(".console small")).to_have_text("idle")
        browser.close()


@pytest.mark.parametrize("engine", ["webkit", "chromium"])
def test_gallery(server, engine):
    with sync_playwright() as pw:
        b = getattr(pw, engine).launch()
        p = b.new_page(viewport=dict(width=390, height=844), has_touch=True)
        errors = monitor(p)
        p.on("dialog", lambda d: d.accept())
        p.add_init_script(
            "window.WebSocket=class extends WebSocket{constructor(...a){super(...a);window.link=this}}"
        )

        def shot(name):
            capture(p, engine + "-" + name)

        def click(name):
            p.get_by_role("button", name=name, exact=True).click()

        def route(name):
            p.get_by_label("Interface").select_option(name)
            p.locator("main").first.wait_for()

        url = server[0] + "/drive"
        t = time.monotonic()
        p.goto(url)
        p.get_by_label("Access key").wait_for()
        measure(engine, "Drive startup", t)
        shot("authentication")
        p.get_by_label("Access key").fill(server[1])
        click("Connect")
        click("Take control")
        click("Arm")
        expect(p.get_by_label("forward", exact=True)).to_be_enabled()
        shot("portrait")
        p.set_viewport_size(dict(width=844, height=390))
        shot("landscape")
        p.locator(".stop").tap()
        expect(p.get_by_role("status")).to_have_text("STOP acknowledged")
        expect(p.get_by_role("button", name="Arm", exact=True)).to_be_visible()
        p.set_viewport_size(dict(width=390, height=844))
        for name, locator in [
            ("Settings", ".settings"),
            ("Diagnostics", ".diagnostics"),
            ("Studio", ".world"),
        ]:
            route(name)
            p.locator(locator).wait_for()
            shot(name.lower())
        p.get_by_label("Fault", exact=True).select_option("blocked")
        expect(p.locator(".console")).to_contain_text("blocked")
        p.locator(".console").evaluate("e=>e.scrollIntoView({block:'center'})")
        shot("fault")
        p.get_by_label("Fault", exact=True).select_option("normal")
        expect(p.locator(".console")).not_to_contain_text("blocked")
        p.set_viewport_size(dict(width=1366, height=768))
        panel = p.locator(".coverage")
        panel.locator("summary").first.click()
        click("Compare routes")
        expect(panel).to_contain_text("Recommended:")
        for name, selector in [
            ("planning", "Recommended:"),
            ("excavation", "Estimated excavation · synthetic"),
        ]:
            panel.get_by_text(selector, exact=False).first.evaluate(
                "e=>e.scrollIntoView({block:'center'})"
            )
            shot(name)
        click("Start simulation")
        t = time.monotonic()
        click("Confirm motion")
        panel.get_by_text("Pause mission", exact=True).wait_for()
        measure(engine, "Confirm to running", t)
        shot("execution")
        panel.get_by_text("Bucket full", exact=True).click()
        panel.get_by_text("Confirm bucket emptied").evaluate(
            "e=>e.scrollIntoView({block:'center'})"
        )
        shot("bucket-pause")
        p.locator(".stop").click()
        p.evaluate("window.link.close()")
        p.get_by_label("Access key").wait_for()
        shot("disconnect")
        assert not errors, errors
        b.close()


def test_installed_assets():
    root = Path("apps/web/dist")
    (entry,) = (root / "assets").glob("index-*.js")
    assert len(gzip.compress(entry.read_bytes())) < 100_000
    manifest = json.loads((root / "drive.webmanifest").read_text())
    assert manifest["start_url"] == "/drive" and manifest["display"] == "standalone"
    assert manifest["orientation"] == "any"
    for n in (180, 192, 512):
        name = f"/tierra-{n}.png"
        if n == 180:
            assert name in (root / "index.html").read_text()
        else:
            assert any(
                i["src"] == name and i["sizes"] == f"{n}x{n}" for i in manifest["icons"]
            )
        assert struct.unpack(">II", (root / name[1:]).read_bytes()[16:24]) == (n, n)


@pytest.mark.parametrize("engine", ["webkit", "chromium"])
def test_setup_and_teach(server, engine):
    with sync_playwright() as pw:
        b = getattr(pw, engine).launch()
        p = b.new_page(viewport=dict(width=390, height=844), has_touch=True)
        errors = monitor(p)
        login(p, (server[0] + "/studio", server[1]))

        def click(name):
            p.get_by_role("button", name=name, exact=True).click()

        click("Take control")
        p.locator(".guide summary").click()
        click("Create crawlspace example")
        expect(p.locator(".world h2")).to_contain_text("Crawlspace")
        p.locator(".guide summary").click()
        p.get_by_label("Setup step").select_option("3")
        click("Show obstacles")
        click("Add circle")
        click("Undo edit")
        expect(p.locator("#objects summary").first).to_contain_text("0 object")
        click("Redo edit")
        click("Save scenario & restart")
        expect(p.locator(".world h2")).not_to_contain_text("Draft")
        click("Zoom in")
        click("Fit")
        p.get_by_label("Scenario map").tap()
        expect(p.locator("#object-0 input").first).to_be_visible()
        p.get_by_text("Teach history", exact=True).click()
        for i in [1, 2]:
            p.get_by_label("Observation note").fill(f"Gap {i}")
            click("Missed area")
            expect(p.locator(".canvas svg title")).to_have_count(i)
            if i == 1:
                p.wait_for_timeout(460)
        expect(p.locator(".advice")).to_contain_text("Repeated missed")
        expect(p.get_by_label("Recover missed edges", exact=False)).not_to_be_checked()
        p.get_by_text("Preparation & timeline").click()
        expect(p.locator("aside p", has_text="Gap 1")).to_be_visible()
        click("Enable recovery in draft")
        expect(p.get_by_label("Recover missed edges", exact=False)).to_be_checked()
        expect(p.locator("#objects summary").first).to_contain_text("1 object")
        click("Undo label")
        expect(p.locator(".advice")).not_to_contain_text("Repeated missed")
        expect(p.locator(".canvas svg title")).to_have_count(1)
        assert not errors, errors
        b.close()


@pytest.mark.parametrize("engine", ["webkit", "chromium"])
def test_repeated_input(server, engine):
    with sync_playwright() as pw:
        b = getattr(pw, engine).launch()
        p = b.new_page(viewport=dict(width=390, height=844), has_touch=True)
        errors = monitor(p)
        p.add_init_script("""window.WebSocket=class extends WebSocket{
          constructor(...a){super(...a);window.link=this}
          send(data){const m=JSON.parse(data);if(m.op==="motion")window.moves=(window.moves||0)+1;super.send(data)}
        }""")
        login(p, (server[0] + "/drive", server[1]))
        p.get_by_text("Take control", exact=True).tap()
        p.get_by_text("Arm", exact=True).tap()
        f = p.get_by_label("forward", exact=True)
        expect(f).to_be_enabled()
        p.evaluate("""()=>{document.documentElement.style.setProperty('--top','47px');
           document.documentElement.style.setProperty('--bottom','34px')}""")
        audit(p)
        start = f.bounding_box()
        t = time.monotonic()
        for _ in range(6):
            p.keyboard.down("w")
            expect(p.locator(".console small")).to_have_text("forward")
            p.keyboard.up("w")
            expect(p.locator(".console small")).to_have_text("cancelled")
        measure(engine, "Six hold and release cycles", t)
        assert p.evaluate("window.moves===6 && window.link.bufferedAmount===0")
        assert f.bounding_box() == start
        assert p.evaluate(
            """performance.getEntriesByType('resource').every(r=>r.name.startsWith(location.origin)&&!r.name.includes('Studio-'))"""
        )
        p.evaluate(
            """()=>{window.changes=0;new MutationObserver(m=>window.changes+=m.length).observe(document.querySelector('.drive'),{subtree:true,characterData:true,childList:true})}"""
        )
        p.wait_for_timeout(1300)
        assert p.evaluate("window.changes<=2")
        p.evaluate(
            "window.link.dispatchEvent(new MessageEvent('message',{data:JSON.stringify({type:'telemetry',v:2})}))"
        )
        expect(p.get_by_label("Access key")).to_be_visible()
        expect(p.locator("output")).to_contain_text("reload")
        assert not errors, errors
        b.close()


@pytest.mark.parametrize("engine", ["webkit", "chromium"])
def test_device(server, engine):
    with sync_playwright() as pw:
        b = getattr(pw, engine).launch()
        p = b.new_page(viewport=dict(width=390, height=844), has_touch=True)
        errors = monitor(p)
        login(p, (server[0] + "/settings", server[1]))
        for name, value in [
            ("Contrast", "Daylight"),
            ("Steering hand", "Left"),
            ("Stick sensitivity", "Gentle"),
            ("Stick dead zone", "45%"),
        ]:
            p.get_by_label(name, exact=True).select_option(value)
        p.get_by_label("Interface").select_option("Drive")
        p.get_by_text("Take control", exact=True).tap()
        p.get_by_text("Arm", exact=True).tap()
        p.get_by_label("Speed preset").select_option("15")
        p.get_by_text("Stick", exact=True).tap()
        stick = p.get_by_label("Four-way joystick")
        expect(stick).to_be_enabled()
        pos = stick.bounding_box()
        x, y = pos["x"] + pos["width"] / 2, pos["y"] + pos["height"] / 2
        assert x < 195
        p.mouse.move(x, y)
        p.mouse.down()
        p.mouse.move(x, y - 10)
        p.wait_for_timeout(180)
        expect(p.locator(".console small")).to_have_text("idle")
        p.mouse.move(x, y - 50)
        expect(p.locator(".console small")).to_have_text("forward")
        p.evaluate("window.dispatchEvent(new Event('orientationchange'))")
        expect(p.locator(".console small")).to_have_text("cancelled")
        p.mouse.move(x, y - 60)
        p.wait_for_timeout(180)
        expect(p.locator(".console small")).to_have_text("cancelled")
        p.mouse.up()
        p.set_viewport_size(dict(width=844, height=390))
        audit(p)
        capture(p, engine + "-daylight-left")
        p.reload()
        p.get_by_label("Access key").fill(server[1])
        p.get_by_text("Connect", exact=True).click()
        expect(stick).to_be_disabled()
        expect(p.locator("html")).to_have_attribute("data-hand", "left")
        expect(p.locator("html")).to_have_attribute("data-contrast", "high")
        expect(p.get_by_text("Take control", exact=True)).to_be_enabled()
        assert server[1] not in p.evaluate(
            "JSON.stringify([localStorage,sessionStorage])"
        )
        assert not errors, errors
        b.close()


@pytest.mark.parametrize("engine", ["webkit", "chromium"])
def test_link_recovery(server, engine):
    with sync_playwright() as pw:
        b = getattr(pw, engine).launch()
        p = b.new_page(viewport=dict(width=375, height=667))
        p.add_init_script("""window.WebSocket=class extends WebSocket{
        constructor(...args){super(...args);window.link=this;this.tail=Promise.resolve()}
        set onmessage(fn){super.onmessage=e=>{
          if(window.drop)return;
          // WebSockets preserve ordering even as latency falls.
          const ready=new Promise(resolve=>setTimeout(resolve,window.delay||0));
          this.tail=this.tail.then(()=>ready).then(()=>fn(e));
        }}}""")
        login(p, (server[0] + "/drive", server[1]))
        observer = b.new_page()
        login(observer, (server[0] + "/drive", server[1]))

        def claim():
            p.get_by_text("Take control", exact=True).click()
            p.get_by_text("Arm", exact=True).click()
            expect(p.get_by_label("forward", exact=True)).to_be_enabled()

        claim()
        p.evaluate("window.delay=120")
        p.wait_for_timeout(300)
        t = time.monotonic()
        p.keyboard.down("w")
        expect(p.locator(".console small")).to_have_text("forward")
        measure(engine, "Motion feedback with 120 ms inbound delay", t)
        observer.locator(".stop").click()
        expect(observer.get_by_role("status")).to_have_text("STOP acknowledged")
        expect(p.get_by_text("Arm", exact=True)).to_be_visible()
        p.keyboard.up("w")
        p.evaluate("window.delay=0")
        for action in (
            "window.drop=true",
            "window.dispatchEvent(new Event('offline'))",
            "window.dispatchEvent(new Event('pagehide'))",
            "window.link.close(4001)",
        ):
            p.get_by_text("Arm", exact=True).click()
            expect(p.get_by_label("forward", exact=True)).to_be_enabled()
            p.keyboard.down("w")
            expect(p.locator(".console small")).to_have_text("forward")
            p.evaluate(action)
            expect(p.get_by_label("Access key")).to_be_visible()
            p.keyboard.up("w")
            expect(observer.get_by_text("Take control", exact=True)).to_be_enabled()
            expect(observer.locator(".console small")).not_to_have_text("forward")
            p.evaluate("window.drop=false")
            t = time.monotonic()
            p.get_by_label("Access key").fill(server[1])
            p.get_by_text("Connect", exact=True).click()
            expect(p.get_by_text("Take control", exact=True)).to_be_enabled()
            measure(engine, "Observer reconnect", t)
            expect(p.get_by_text("Arm", exact=True)).to_be_disabled()
            p.get_by_text("Take control", exact=True).click()
        b.close()
