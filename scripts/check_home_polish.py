"""Measure home rotation on actual mouse and emulated touchscreen input."""
from pathlib import Path
from time import monotonic

from playwright.sync_api import sync_playwright

OUT = Path("artifacts/home-polish")


def drag(page, mobile):
    box = page.locator(".hero .scene canvas").bounding_box()
    x = box["x"] + box["width"] * .45
    y = box["y"] + box["height"] * .48
    dx = box["height"] * .08
    if mobile:
        cdp = page.context.new_cdp_session(page)
        for i in range(6):
            cdp.send("Input.dispatchTouchEvent", {
                "type": "touchMove" if i else "touchStart",
                "touchPoints": [{"x": x + dx * i / 5, "y": y}],
            })
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        cdp.detach()
    else:
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + dx, y, steps=5)
        page.mouse.up()


def check_drag(page, mobile, angle, screenshot=None):
    before = page.evaluate(angle)
    drag(page, mobile)
    released = monotonic()
    value = page.evaluate(angle)
    assert abs(value - before) > .1, (before, value)
    page.wait_for_timeout(1600)
    assert abs(page.evaluate(angle) - value) < .0001
    page.wait_for_timeout(max(0, 3000 - (monotonic() - released)*1000))
    resumed = page.evaluate(angle)
    if screenshot:
        page.screenshot(path=screenshot)
    page.wait_for_timeout(300)
    again = page.evaluate(angle)
    print("Angles before drag, released, 3s, later", before, value, resumed, again, flush=True)
    assert abs(resumed - value) > .004 and abs(again - resumed) > .004


def capture(browser, mobile):
    name = "mobile" if mobile else "desktop"
    page = browser.new_page(viewport={"width": 390 if mobile else 1440, "height": 844 if mobile else 1100},
                            is_mobile=mobile, has_touch=mobile)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # Exercise the interactive preview with a slow background transfer.
    # The companion motion test checks the loaded Three.js camera.
    cdp = page.context.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Network.emulateNetworkConditionsByRule", {
        "offline": False,
        "matchedNetworkConditions": [{
            "urlPattern": "http://127.0.0.1:8765/data/anatomy/mcns/mcns-model.ctsk.gz", "latency": 150,
            "downloadThroughput": 100_000, "uploadThroughput": 93_750,
        }],
    })
    page.add_init_script("""new MutationObserver(() => {
        const scene = document.querySelector('.hero .scene[data-first-frame]');
        if (!scene || window.posterCheck) return;
        const poster = scene.querySelector('.viewer-placeholder');
        const image = poster.querySelector('img');
        const bounds = node => JSON.stringify(node.getBoundingClientRect());
        window.posterCheck = getComputedStyle(image).objectFit === 'cover'
          && getComputedStyle(poster).transitionDuration === '0.8s'
          && bounds(image) === bounds(scene.querySelector('canvas'));
    }).observe(document, {subtree:true,attributes:true,attributeFilter:['data-first-frame']})""")
    page.goto("http://127.0.0.1:8765/index.html", wait_until="commit")
    start = monotonic()
    for seconds in (.5, 3):
        page.wait_for_timeout(max(0, (start+seconds-monotonic())*1000))
        page.screenshot(path=OUT / f"{name}-{seconds}s.png")
    assert page.evaluate("window.posterCheck")
    assert not page.locator('.viewer-placeholder').count()
    angle = "document.querySelector('.anatomy-preview').rotation"
    check_drag(page, mobile, angle, OUT / f"{name}-release-3s.png")
    page.get_by_role("button", name="Pause rotation").click()
    drag(page, mobile)
    paused = page.evaluate(angle)
    page.wait_for_timeout(3100)
    assert page.evaluate(angle) == paused
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"])
        for mobile in (False, True):
            capture(browser, mobile)
        browser.close()
