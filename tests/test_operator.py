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
        audit(p)
        capture(p, f"{engine}-{w}x{h}-drive")
        if touch:
            btn("forward").tap()
        else:
            p.keyboard.down("w")
            expect(p.locator(".console small")).to_have_text("forward")
            p.keyboard.up("w")
            expect(p.locator(".console small")).to_have_text("cancelled")
        press("Mode: Hold")
        expect(btn("left")).to_be_enabled()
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
