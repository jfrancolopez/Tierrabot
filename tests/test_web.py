import os

import pytest
from playwright.sync_api import Error, expect, sync_playwright


def login(page, server):
    url, key = server
    page.goto(url)
    page.get_by_label("Access key").fill(key)
    page.get_by_text("Connect", exact=True).click()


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
        if mobile:
            button("forward").tap()
        else:
            p.keyboard.down("w")
            p.wait_for_timeout(280)
            p.keyboard.down("w")
            p.keyboard.up("w")
        p.wait_for_timeout(380)
        expect(p.get_by_text("Estimate ·")).to_contain_text("1.04")
        button("Mode: Step").click()
        p.wait_for_timeout(180)
        p.keyboard.down("ArrowUp")
        expect(p.locator(".console small")).to_have_text("forward")
        p.evaluate("window.dispatchEvent(new Event('blur'))")
        expect(p.locator(".console small")).to_have_text("cancelled")
        p.keyboard.up("ArrowUp")
        p.keyboard.press("Space")
        expect(button("Arm")).to_be_visible()
        if mobile:
            button("Arm").tap()
            expect(button("forward")).to_be_enabled()
            p.keyboard.down("w")
            expect(p.locator(".console small")).to_have_text("forward")
            button("Bucket full").tap()
            p.keyboard.up("w")
            expect(button("Arm")).to_be_visible()
            expect(p.get_by_text("Latest · Bucket full")).to_be_visible()
            button("Undo label").tap()
            expect(p.get_by_text("Latest · Undo")).to_be_visible()
            expect(button("forward")).to_be_disabled()
        button("＋ Marker").click()
        p.get_by_text("Map tools", exact=False).click()
        button("Save rectangle & marks").click()
        expect(button("Load Demo")).to_be_visible()
        p.reload()
        login(p, server)
        button("Take control").click()
        p.get_by_text("Map tools", exact=False).click()
        button("Load Demo").click()
        expect(p.get_by_text("Map tools", exact=False)).to_contain_text("r1")
        browser.close()
