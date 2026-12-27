"""Disposable operator journeys. No connection to a live installation."""

import pytest
from playwright.sync_api import expect, sync_playwright

from .conftest import capture
from .test_web import login

VIEWPORTS = [
    (390, 844),
    (844, 390),
    (375, 667),
    (430, 932),
    (768, 1024),
    (1366, 768),
    (1920, 1080),
]


def monitor(p):
    errors = []
    p.set_default_timeout(6500)
    p.on("pageerror", lambda e: errors.append(type(e).__name__))
    p.on(
        "console",
        lambda m: errors.append("console error") if m.type == "error" else None,
    )
    p.on("requestfailed", lambda r: errors.append(r.resource_type))
    p.on("response", lambda r: errors.append(r.status) if r.status >= 400 else None)
    return errors


def audit(p):
    issues = p.evaluate("""() => {
    const problems=[], stop=document.querySelector('.stop'), sr=stop.getBoundingClientRect();
    if(document.documentElement.scrollWidth>innerWidth) problems.push("overflow");
    const hit=(el,r)=>el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
    if(sr.bottom>innerHeight+1 || sr.top<0 || !hit(stop,sr)) problems.push("STOP");
    const buttons=[...document.querySelectorAll('.drive button,.drive select,header button,header select,.stop')];
    for(const [index,b] of buttons.entries()){
      const r=b.getBoundingClientRect();
      if(!r.width||!r.height) continue;
      if(r.width<44||r.height<44||r.left<0||r.right>innerWidth+1||r.bottom>innerHeight+1||!hit(b,r))
        problems.push("unreachable "+(b.ariaLabel||b.innerText.slice(0,20)));
      if(buttons.slice(0,index).some(el=>{
        const a=el.getBoundingClientRect();
        return Math.min(a.right,r.right)-Math.max(a.left,r.left)>1&&Math.min(a.bottom,r.bottom)-Math.max(a.top,r.top)>1;
      }))problems.push("overlap "+b.innerText.slice(0,20))
    }
    for (const b of document.querySelectorAll('button, select, summary')){
      let r=b.getBoundingClientRect();
      if(!r.width || !r.height || r.bottom<0 || r.top>innerHeight) continue;
      const name=b.ariaLabel||b.innerText.slice(0,25);
      if(parseFloat(getComputedStyle(b).fontSize)<11) problems.push("small "+name);
      if(b.matches("button") && (r.height<24 || r.width<24 || b.scrollWidth>b.clientWidth+2))problems.push("clipped "+name);
      if(b.matches(".console button") && r.top>=80 && r.bottom<sr.top && !hit(b,r))problems.push("blocked "+name);
    }
    return problems;}""")
    assert not issues, issues


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
@pytest.mark.parametrize("w,h", VIEWPORTS)
def test_operator(server, engine, w, h):
    with sync_playwright() as pw:
        b = getattr(pw, engine).launch()
        touch = w < 1000
        p = b.new_page(viewport=dict(width=w, height=h), has_touch=touch)
        errors = monitor(p)
        p.add_init_script(
            "window.WebSocket=class extends WebSocket{constructor(...a){super(...a);window.link=this}}"
        )
        login(p, (server[0] + "/drive", server[1]))

        def btn(name):
            return p.get_by_role("button", name=name, exact=True)

        def press(name):
            if touch:
                btn(name).tap()
            else:
                btn(name).click()

        press("Take control")
        press("Arm")
        expect(btn("forward")).to_be_enabled()
        if w == 844:
            p.add_style_tag(content=":root{--left:47px;--right:47px;--bottom:21px}")
        elif w in (390, 430):
            p.add_style_tag(content=":root{--top:47px;--bottom:34px}")
        audit(p)
        assert p.evaluate("window.scrollY===0")
        capture(p, f"{engine}-{w}x{h}-drive")
        if touch:
            btn("forward").tap()
            expect(p.locator(".console small")).to_have_text("cancelled")
        else:
            p.keyboard.down("w")
            expect(p.locator(".console small")).to_have_text("forward")
            p.keyboard.up("w")
            expect(p.locator(".console small")).to_have_text("cancelled")
        press("Mode: Hold")
        expect(btn("left")).to_be_enabled()
        audit(p)
        assert p.evaluate("document.documentElement.scrollHeight<=innerHeight+1")
        if touch:
            press("left")
        else:
            p.keyboard.press("a")
        expect(p.locator(".console small")).to_have_text("left")
        p.locator(".stop").click()
        expect(btn("Arm")).to_be_visible()
        p.get_by_label("Interface").select_option("Studio")
        p.locator(".coverage summary").first.click()
        audit(p)
        p.evaluate("window.link.close()")
        expect(p.get_by_label("Access key")).to_be_visible()
        p.reload()
        assert p.url.endswith("/studio")
        expect(p.get_by_label("Access key")).to_be_visible()
        assert not errors, errors
        b.close()


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_transfer(server, engine):
    with sync_playwright() as pw:
        browser = getattr(pw, engine).launch()
        a, b = [browser.new_page() for _ in range(2)]
        for p in [a, b]:
            login(p, (server[0] + "/drive", server[1]))
        a.get_by_text("Take control", exact=True).click()
        expect(b.get_by_text("Take control", exact=True)).to_be_disabled()
        a.get_by_text("Release", exact=True).click()
        b.get_by_text("Take control", exact=True).click()
        b.get_by_text("Arm", exact=True).click()
        expect(b.get_by_text("Disarm", exact=True)).to_be_visible()
        b.reload()
        expect(a.get_by_text("Take control", exact=True)).to_be_enabled()
        expect(a.get_by_text("Arm", exact=True)).to_be_disabled()
        browser.close()


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_excavation_journey(server, engine):
    with sync_playwright() as pw:
        browser = getattr(pw, engine).launch()
        p = browser.new_page(viewport={"width": 1366, "height": 900})
        errors = monitor(p)
        p.on("dialog", lambda d: d.accept())
        login(p, (server[0] + "/studio", server[1]))

        def click(name):
            p.get_by_text(name, exact=True).click()

        click("Take control")
        p.get_by_label("Interface").select_option("Settings")
        p.get_by_label("Chassis length").fill("0.6")
        p.get_by_label("Chassis width").fill("0.5")
        p.get_by_label("Conveyor width").fill("0.45")
        p.get_by_label("Profile name").fill("QA chassis")
        click("Automatic start placement")
        click("Find nearest valid start")
        click("Apply automatic start & restart")
        expect(p.get_by_text("Active: QA chassis", exact=False)).to_be_visible()
        p.get_by_label("Interface").select_option("Studio")
        p.locator("summary", has_text="Map editor").click()
        click("Add rectangle")
        click("2 · rectangle obstacle")
        p.get_by_label("Exclusion zone").last.check()
        click("Save scenario & restart")
        expect(p.locator(".world h2")).not_to_contain_text("Draft")
        expect(p.get_by_text("Map editor · 2", exact=False)).to_be_visible()
        p.locator(".coverage summary").first.click()
        click("Design Comparison")
        click("Compare designs")
        click("Turns")
        expect(p.locator(".comparison tbody tr")).to_have_count(3)
        capture(p, engine + "-designs")
        with p.expect_download() as download:
            click("Export CSV")
        assert "Compact" in download.value.path().read_text()
        p.locator("summary", has_text="Map editor").click()
        click("2 · rectangle exclusion")
        p.get_by_text("Delete object").last.click()
        click("1 · rectangle obstacle")
        click("Delete object")
        click("Scenario & start")
        p.get_by_label("Room width").fill("1.4")
        p.get_by_label("Room length").fill("1.4")
        p.get_by_label("Scenario name").fill("QA cell")
        click("Save as starting position")
        expect(p.locator(".world h2")).not_to_contain_text("Draft")
        expect(p.locator(".world h2")).to_contain_text("QA cell")
        old = p.locator(".world").element_handle()
        click("Reset to start")
        old.wait_for_element_state("hidden")
        p.get_by_label("Simulation speed").select_option("5")
        p.locator(".coverage summary").first.click()
        click("Excavation · synthetic terrain")
        p.get_by_label("Surface").select_option("hill")
        p.get_by_label("Excavate on each pass").check()
        p.get_by_label("Passes (1–10)").fill("2")
        click("Mission library")
        click("Save mission")
        expect(p.get_by_text("Load First pass", exact=True)).to_be_visible()
        for run in range(2):
            click("Compare routes")
            click("Start simulation")
            click("Confirm motion")
            expect(p.locator(".coverage summary").first).to_contain_text(
                "Completed", timeout=18000
            )
            p.get_by_label("Terrain layer").select_option("Remaining depth")
            p.get_by_text("Estimated excavation · synthetic").evaluate(
                "el=>el.scrollIntoView({block:'center'})"
            )
            expect(p.locator(".coverage")).not_to_contain_text("Removed 0.0000")
            capture(p, engine + "-terrain")
            if not run:
                click("Load First pass")
                expect(p.locator(".coverage summary").first).to_contain_text("Draft")
                p.get_by_label("Simulation speed").select_option("5")
                p.locator(".coverage summary").first.click()
        assert not errors, errors
        browser.close()
