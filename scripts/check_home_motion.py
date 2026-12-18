"""Exercise the actual home camera in Chromium with a small software rendering area."""
from playwright.sync_api import sync_playwright
from check_home_polish import check_drag, drag


def check_motion(browser, mobile):
    page = browser.new_page(
        viewport={"width": 390 if mobile else 1280, "height": 900},
        is_mobile=mobile, has_touch=mobile,
        reduced_motion="reduce" if mobile else "no-preference",
    )
    page.set_default_timeout(120_000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))

    # Observe the real camera without exposing viewer internals in production.
    def observe(route):
        response = route.fetch()
        route.fulfill(response=response, body=response.text() + """
          const render = AnatomyView.prototype.requestRender;
          AnatomyView.prototype.requestRender = function() {
            window.viewer = this;
            return render.call(this);
          };
        """)

    page.route("**/scene3d.mjs", observe)
    page.goto("http://127.0.0.1:8765/index.html", wait_until="commit")
    # Guarantee enough scroll distance even when the desktop content fits.
    page.add_style_tag(content="""
        body { min-height: 250vh }
        .hero .scene { width: 300px !important; height: 180px !important; }
    """)
    page.wait_for_function("window.viewer?.container.dataset.tubesReady === 'true'")
    # Keep one real neuron after the first frame to bound software rendering cost.
    page.evaluate("""() => {
        viewer.glass.visible = false;
        viewer.lines.visible = false;
        viewer.color(new Set(), new Set([viewer.tubeNodes.keys().next().value]));
    }""")
    scene = page.locator(".hero .scene")
    play = scene.get_by_role("button", name="Play rotation")
    pause = scene.get_by_role("button", name="Pause rotation")

    def moving():
        page.evaluate("window.startAngle = viewer.controls.getAzimuthalAngle()")
        page.wait_for_function("Math.abs(viewer.controls.getAzimuthalAngle() - startAngle) > 0.003")

    def stationary():
        play.wait_for()
        angle = page.evaluate("viewer.controls.getAzimuthalAngle()")
        page.wait_for_timeout(350)
        assert page.evaluate("viewer.controls.getAzimuthalAngle()") == angle

    if mobile:
        stationary()
        play.click()
    moving()
    check_drag(page, mobile, 'viewer.controls.getAzimuthalAngle()')
    moving()
    pause.click()
    drag(page, mobile)
    page.wait_for_timeout(3100)
    stationary()
    play.click()
    moving()
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_function("!viewer.visible")
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_function("viewer.visible")
    moving()
    assert not errors, errors
    print("mobile" if mobile else "desktop", "home motion passed", flush=True)
    page.close()


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"])
    for mobile in (False, True):
        check_motion(browser, mobile)
    browser.close()
