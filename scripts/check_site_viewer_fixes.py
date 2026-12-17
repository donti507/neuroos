"""Capture the home, selected Surface and gallery on desktop and mobile."""
from pathlib import Path
from shutil import which
from time import monotonic

from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:8765"
out = Path("artifacts/site-viewer-fixes")
out.mkdir(parents=True, exist_ok=True)
poster = Path("site/assets/hero_front.jpg")
movie = Path("site/assets/turntable.mp4")
for asset in (poster, movie):
    if not asset.exists():
        print(f"::warning::{asset} absent, capturing the fallback state", flush=True)


def capture(browser, name, width, height):
    mobile = name == "mobile"
    page = browser.new_page(viewport={"width": width, "height": height},
                            is_mobile=mobile, has_touch=mobile, reduced_motion="reduce")
    page.set_default_timeout(180_000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base + "/index.html", wait_until="commit")
    start = monotonic()
    hero = page.locator(".hero .scene")
    for seconds in (0.5, 3):
        page.wait_for_timeout(max(0, (start + seconds - monotonic()) * 1000))
        page.screenshot(path=out / f"{name}-home-{seconds}s.png")
    assert not hero.locator('img[src*="neuroos_hero"]').count()
    page.wait_for_function("document.querySelector('.hero .scene').dataset.firstFrame === 'true'")
    hero.locator(".viewer-placeholder").wait_for(state="detached")
    if poster.exists():
        assert page.evaluate("""async () => {
            const img = new Image(); img.src = 'assets/hero_front.jpg';
            await img.decode(); return img.naturalWidth > 0;
        }""")

    page.goto(base + "/gallery.html")
    video = page.locator('video[src="assets/turntable.mp4"]')
    assert video.evaluate("v => v.autoplay && v.muted && v.loop && v.playsInline")
    assert page.locator("#turntable-caption").text_content() == (
        "Male CNS compass circuit, 434 neurons, neuPrint meshes, rendered in Blender"
    )
    if movie.exists():
        page.wait_for_function("""() => {
            const v = document.querySelector('video');
            if (v.error) throw Error(v.error.message);
            return v.videoWidth > 0 && !v.paused && v.currentTime > 0;
        }""", timeout=30_000)
    page.screenshot(path=out / f"{name}-gallery.png", full_page=True)

    page.goto(base + "/explore.html")
    scene = page.locator('[data-scene="original"]')
    scene.get_by_role("button", name="Surface", exact=True).click()
    search = page.locator("[data-neuron-search]")
    search.fill("14507")
    search.press("Enter")
    search.blur()
    page.wait_for_function("""() => {
        const d = document.querySelector('[data-scene=original]').dataset;
        return d.ultraNeuron === '14507' || d.ultraError === '14507';
    }""")
    assert scene.get_attribute("data-ultra-neuron") == "14507"
    overlap = float(scene.get_attribute("data-ultra-overlap"))
    assert overlap > 0.9, overlap
    badge = scene.locator(".ultra-status")
    assert badge.inner_text() == "Ultra detail · 14507"
    box = badge.bounding_box()
    assert box["height"] < 36
    fullscreen = scene.locator(".stage-fullscreen")
    if fullscreen.is_visible():
        assert fullscreen.bounding_box()["y"] >= box["y"] + box["height"]
    canvas = scene.locator("canvas")
    canvas.evaluate("c => c.scrollIntoView({block:'center', behavior:'instant'})")
    # Zoom toward the selected neuron's arbor and wait for the scale to change.
    scale = scene.locator(".scale i")
    before = scale.bounding_box()["width"]
    canvas.evaluate("""(c, deltaY) => {
        const b = c.getBoundingClientRect();
        c.dispatchEvent(new WheelEvent('wheel', {clientX:b.x+b.width*.5,
            clientY:b.y+b.height*.53, deltaY, bubbles:true, cancelable:true}));
    }""", -850 if mobile else -1200)
    page.wait_for_function("""w => document.querySelector('[data-scene=original] .scale i')
        .getBoundingClientRect().width > w * 1.3""", arg=before)
    assert scene.get_attribute("data-ultra-neuron") == "14507"
    scene.screenshot(path=out / f"{name}-14507-ultra.png")
    assert not errors, errors
    print(f"{name} 14507 world-space IoU {overlap:.5f}", flush=True)
    page.close()


with sync_playwright() as playwright:
    # Chrome supports H.264 playback on Linux CI runners.
    chrome = which("google-chrome") if movie.exists() else None
    browser = playwright.chromium.launch(executable_path=chrome,
        args=["--enable-webgl", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    capture(browser, "desktop", 1440, 1000)
    capture(browser, "mobile", 390, 844)
    browser.close()
