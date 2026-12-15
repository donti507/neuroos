"""Verify the default Smooth rendering and retained Surface mode."""
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("artifacts/site-tubes")
out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(args=["--enable-webgl", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    for name, size in (("desktop", {"width": 1440, "height": 1000}),
                       ("mobile", {"width": 390, "height": 844})):
        page = browser.new_page(viewport=size, device_scale_factor=1, is_mobile=name=="mobile", has_touch=name=="mobile")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8765/explore.html", timeout=120000)
        scene = page.locator('[data-scene="original"]')
        smooth = scene.get_by_role("button", name="Smooth", exact=True)
        surface = scene.get_by_role("button", name="Surface", exact=True)
        smooth.wait_for(timeout=180000)
        page.wait_for_function("Number(document.querySelector('[data-scene=original]').dataset.tubeCount)>0", timeout=180000)
        assert smooth.get_attribute("aria-pressed") == "true"
        assert scene.get_attribute("data-render-mode") == "smooth"
        surface.wait_for(timeout=180000)
        scene.scroll_into_view_if_needed()
        page.wait_for_timeout(500)
        scene.screenshot(path=str(out / f"{name}-smooth.png"), timeout=120000)
        surface.click()
        assert scene.get_attribute("data-render-mode") == "surface"
        assert surface.get_attribute("aria-pressed") == "true"
        page.wait_for_timeout(500)
        scene.screenshot(path=str(out / f"{name}-surface.png"), timeout=120000)
        smooth.click()
        assert scene.get_attribute("data-render-mode") == "smooth"
        assert not errors, errors
        page.close()
    browser.close()
