"""Capture the same viewer before/after with real Playwright Chromium."""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("artifacts/site-smooth")
out.mkdir(parents=True, exist_ok=True)
notes = []
with sync_playwright() as p:
    browser = p.chromium.launch(args=["--enable-webgl", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    for phase, port in (("before", 8766), ("after", 8765)):
        for name, size in (("desktop", {"width": 1440, "height": 1000}), ("mobile", {"width": 390, "height": 844})):
            page = browser.new_page(viewport=size, device_scale_factor=1, is_mobile=name=="mobile", has_touch=name=="mobile")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{port}/explore.html", timeout=120000)
            scene = page.locator('[data-scene="original"]')
            scene.get_by_role("button", name="Surface", exact=True).wait_for(timeout=180000)
            if phase == "after":
                assert scene.get_attribute("data-mesh-ready") == "true"
                assert scene.get_attribute("data-hd-neuron") is None
            else:
                page.wait_for_function("document.querySelector('[data-scene=original]').dataset.hdFamilies?.includes('EPG')", timeout=180000)
            scene.scroll_into_view_if_needed()
            page.wait_for_timeout(500)
            scene.screenshot(path=str(out / f"{phase}-{name}-overview.png"), timeout=120000)
            search = page.locator('[data-neuron-search]')
            neuron = page.evaluate("""async () => {
                const m=await (await fetch('data/anatomy/mcns/meshes/manifest.json')).json();
                return m.hd.files.EPG.ids[0];
            }""")
            search.fill(str(neuron))
            search.press("Enter")
            search.blur()
            if phase == "after":
                page.wait_for_function("(id) => document.querySelector('[data-scene=original]').dataset.hdNeuron === id", arg=str(neuron), timeout=180000)
                toggle = scene.get_by_role("button", name="High detail")
                toggle.click()
                assert scene.get_attribute("data-hd-neuron") is None
                toggle.click()
                page.wait_for_function("(id) => document.querySelector('[data-scene=original]').dataset.hdNeuron === id", arg=str(neuron), timeout=180000)
            scene.scroll_into_view_if_needed()
            page.wait_for_timeout(500)
            scene.screenshot(path=str(out / f"{phase}-{name}-selected.png"), timeout=120000)
            # Browser rAF cadence during identical interactive orbit, not hardware GPU throughput.
            box = scene.locator("canvas").bounding_box()
            page.mouse.move(box["x"]+box["width"]*.5, box["y"]+box["height"]*.5)
            page.mouse.down()
            page.evaluate("""() => { window.__frames=[]; window.__measure=true;
                const tick=t=>{window.__frames.push(t); if(window.__measure) requestAnimationFrame(tick);}; requestAnimationFrame(tick); }""")
            for i in range(36):
                page.mouse.move(box["x"]+box["width"]*.5+i*1.5, box["y"]+box["height"]*.5+i*.4)
                page.wait_for_timeout(30)
            page.mouse.up()
            fps = page.evaluate("""() => {window.__measure=false; const a=window.__frames; return a.length>1 ? 1000*(a.length-1)/(a.at(-1)-a[0]) : null;}""")
            notes.append({"phase":phase,"viewport":name,"browser_raf_fps":fps,"ao":scene.get_attribute("data-ao"),"backend":"Chromium SwiftShader software rendering"})
            assert not errors, errors
            page.close()
    browser.close()
(out / "fps.json").write_text(json.dumps(notes,indent=2)+"\n")
print(json.dumps(notes,indent=2))
