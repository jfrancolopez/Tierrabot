import os

import pytest
from playwright.sync_api import Error, expect, sync_playwright

from .conftest import capture


def login(page, server):
    url, key = server
    page.goto(url)
    page.get_by_label("Access key").fill(key)
    page.get_by_text("Connect", exact=True).click()


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_coverage(server, engine):
    with sync_playwright() as pw:
        browser = getattr(pw, engine).launch()
        mobile = engine == "webkit"
        p = browser.new_page(
            viewport={"width": 390 if mobile else 1440, "height": 960}, has_touch=mobile
        )
        p.set_default_timeout(6000)
        p.on("dialog", lambda dialog: dialog.accept())
        login(p, (server[0] + "/studio", server[1]))
        p.get_by_text("Take control", exact=True).click()
        panel = p.locator(".coverage")
        panel.locator("summary").first.click()

        def click(name):
            panel.get_by_role("button", name=name, exact=True).click()

        click("Compare routes")
        expect(panel).to_contain_text("Recommended:")
        panel.get_by_text("Route comparison").click()
        expect(panel.locator("tbody tr")).to_have_count(16)
        expect(panel.locator(".route-gallery svg")).to_have_count(4)
        panel.locator(".route-gallery").scroll_into_view_if_needed()
        capture(p,engine+"-routes")
        click("Choose route 3")
        expect(panel).to_contain_text("Selected #3:")
        panel.get_by_text("Route comparison").click()
        expect(
            panel.get_by_role("button", name="Choose route 3", exact=True)
        ).to_be_disabled()
        if mobile:
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        panel.get_by_text("Route comparison").click()
        click("Preview animation")
        click("End preview")
        click("Start simulation")
        expect(panel).to_contain_text("with route #3")
        click("Confirm motion")
        click("Pause mission")
        click("Resume mission")
        click("Confirm motion")
        click("Bucket full")
        panel.get_by_text("Confirm bucket emptied").scroll_into_view_if_needed()
        capture(p,engine+"-bucket")
        click("Confirm bucket emptied")
        click("Resume mission")
        click("Confirm motion")
        p.locator(".stop").click()
        expect(panel.locator("summary").first).to_contain_text("Interrupted")
        browser.close()


@pytest.mark.parametrize(
    "engine,mobile", [("chromium", False), ("chromium", True), ("webkit", True)]
)
def test_drive(server, engine, mobile):
    with sync_playwright() as pw:
        try:
            browser = getattr(pw, engine).launch()
        except Error as e:
            if (
                engine == "webkit"
                and not os.getenv("REQUIRE_WEBKIT")
                and ("missing" in str(e) or "shared libraries" in str(e))
            ):
                pytest.skip(str(e)[:150])
            raise
        p = browser.new_page(
            viewport=dict(width=390 if mobile else 1280, height=844), has_touch=mobile
        )
        login(p, server)

        def button(name):
            return p.get_by_role("button", name=name, exact=True)

        button("Take control").click()
        button("Arm").click()
        expect(button("forward")).to_be_enabled()
        expect(p.get_by_label("Interface")).to_have_value(
            "Drive" if mobile else "Studio"
        )
        button("Mode: Hold").click()
        if mobile:
            button("forward").tap()
        else:
            p.keyboard.down("w")
            p.wait_for_timeout(280)
            p.keyboard.down("w")
            p.keyboard.up("w")
        p.wait_for_timeout(380)
        expect(p.get_by_text("0.44", exact=False).first).to_be_visible()
        button("Mode: Step").click()
        p.wait_for_timeout(180)
        p.keyboard.down("ArrowUp")
        expect(p.locator(".console small")).to_have_text("forward")
        p.evaluate("window.dispatchEvent(new Event('blur'))")
        expect(p.locator(".console small")).to_have_text("cancelled")
        p.keyboard.up("ArrowUp")
        p.keyboard.press("Space")
        expect(p.get_by_role("status")).to_have_text("STOP acknowledged")
        expect(button("Arm")).to_be_visible()
        if mobile:
            button("Arm").tap()
            expect(button("forward")).to_be_enabled()
            p.keyboard.down("w")
            expect(p.locator(".console small")).to_have_text("forward")
            button("Bucket full").tap()
            p.keyboard.up("w")
            expect(button("Arm")).to_be_visible()
            p.get_by_label("Interface").select_option("Studio")
            p.get_by_text("Teach history", exact=True).click()
            expect(p.get_by_text("Latest · Bucket full")).to_be_visible()
            button("Undo label").tap()
            expect(p.get_by_text("Latest · Undo")).to_be_visible()
            expect(button("forward")).to_be_disabled()
        button("+ Marker").click()
        p.get_by_text("Map tools", exact=False).click()
        button("Save rectangle & marks").click()
        expect(button("Load Demo")).to_be_visible()
        p.reload()
        login(p, (server[0] + "/studio", server[1]))
        button("Take control").click()
        p.get_by_text("Map tools", exact=False).click()
        button("Load Demo").click()
        expect(p.get_by_text("Map tools", exact=False)).to_contain_text("r1")
        browser.close()


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_landscape_cancel_and_stop(server, engine):
    with sync_playwright() as pw:
        browser = getattr(pw, engine).launch()
        p = browser.new_page(viewport={"width": 844, "height": 390}, has_touch=True)
        resources = []
        p.on("request", lambda req: resources.append(req.url))
        login(p, (server[0] + "/drive", server[1]))

        def button(name):
            return p.get_by_role("button", name=name, exact=True)

        button("Take control").tap()
        button("Arm").tap()
        f = button("forward")
        expect(f).to_be_enabled()
        assert not any("Studio-" in url for url in resources)
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert (
            button("reverse").bounding_box()["y"]
            + button("reverse").bounding_box()["height"]
            <= 390
        )
        # Interrupt a captured pointer rather than simulating a click.
        pos = f.bounding_box()
        p.mouse.move(pos["x"] + 10, pos["y"] + 10)
        p.mouse.down()
        expect(p.locator(".console small")).to_have_text("forward")
        f.dispatch_event("pointercancel")
        expect(p.locator(".console small")).to_have_text("cancelled")
        p.mouse.up()
        p.locator(".stop").tap()
        expect(p.get_by_role("status")).to_have_text("STOP acknowledged")
        p.reload()
        expect(p.get_by_label("Access key")).to_be_visible()
        browser.close()


def test_scenario_editor(server):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        p = browser.new_page()
        p.set_default_timeout(5000)
        login(p, (server[0] + "/studio", server[1]))
        p.get_by_text("Take control", exact=True).click()
        p.get_by_text("Scenario & start", exact=True).click()
        p.get_by_label("Starting position", exact=True).select_option("Top right")
        expect(p.get_by_label("Start X")).to_have_value("4.6")
        for unit, value in [
            ("cm", 460),
            ("in", 4.6 / 0.0254),
            ("ft", 4.6 / 0.3048),
            ("m", 4.6),
        ]:
            p.get_by_label("Length units").select_option(unit)
            assert float(p.get_by_label("Start X").input_value()) == pytest.approx(
                value
            )
        p.get_by_label("Start X").fill("0.1")
        p.get_by_text("Save as starting position").click()
        expect(p.get_by_role("status")).to_contain_text("intersects")
        p.get_by_label("Start X").fill("1.2")
        p.get_by_text("Save as starting position").click()
        expect(p.get_by_role("status")).to_have_text("Scenario ready")
        expect(p.locator(".stats")).to_contain_text("1.2, 6.2")
        p.get_by_label("Interface").select_option("Settings")
        p.get_by_label("Profile name").fill("Trial")
        p.get_by_label("Bucket").select_option("10")
        p.get_by_text("Save profile & restart").click()
        expect(p.get_by_text("Active: Trial", exact=False)).to_be_visible()
        p.get_by_label("Interface").select_option("Diagnostics")
        expect(p.get_by_text("Synthetic feedback", exact=False)).to_be_visible()
        browser.close()
