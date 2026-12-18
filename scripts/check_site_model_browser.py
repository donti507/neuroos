"""Check the model guide and dataset-specific links on the generated site."""
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:8765/"
out = Path("artifacts/site-model")
out.mkdir(parents=True, exist_ok=True)


def check_source(panel, dataset, neuron_id):
    codex = dataset == "flywire"
    label = "Open in FlyWire Codex" if codex else "Open in neuPrint"
    link = panel.get_by_role("link", name=label)
    link.wait_for()
    assert link.get_attribute("target") == "_blank"
    assert "noopener" in link.get_attribute("rel")
    url = urlsplit(link.get_attribute("href"))
    params = parse_qs(url.query)
    if codex:
        assert url.hostname == "codex.flywire.ai" and params["root_id"] == [neuron_id]
    else:
        assert url.hostname == "neuprint.janelia.org"
        assert params["qr[0][pm][neuron_id]"] == [neuron_id]
        assert params["dataset"] == ["hemibrain:v1.2.1" if dataset == "hemibrain" else "male-cns:v1.0"]


def capture(browser, name, width, height):
    mobile = name == "mobile"
    page = browser.new_page(viewport=dict(width=width, height=height), is_mobile=mobile,
                            has_touch=mobile, reduced_motion="reduce",
                            permissions=["clipboard-read", "clipboard-write"])
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(120_000)

    def shot(label):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), label
        page.screenshot(path=out / f"{name}-{label}.png", full_page=True)

    page.goto(base + "docs.html")
    if mobile:
        page.locator(".menu").click()
    page.locator('#primary-nav a[href="own-model.html"]').click()
    page.wait_for_url("**/own-model.html")
    shot("own-model")
    examples = page.locator(".example")
    assert examples.count() == 3
    for example in examples.all():
        button = example.locator("button")
        button.click()
        page.wait_for_function("b => b.textContent === 'Copied'", arg=button.element_handle(), timeout=5000)
        assert page.evaluate("navigator.clipboard.readText()") == example.locator("code").text_content()

    for dataset, neuron_id in (("mcns", "14507"), ("flywire", "720575940604708832"),
                               ("hemibrain", "5813022274")):
        page.goto(base + f"neuron.html?dataset={dataset}&id={neuron_id}")
        check_source(page.locator("#neuron-profile"), dataset, neuron_id)
        if dataset == "mcns":
            page.locator("#neuron-profile svg").wait_for()
        shot(dataset)

    page.goto(base + "explore.html?id=14507")
    panel = page.locator("[data-neuron-detail]")
    check_source(panel, "mcns", "14507")
    page.locator('[data-scene="original"][data-first-frame="true"]').wait_for()
    panel.locator("..").screenshot(path=out / f"{name}-inspector.png")
    assert not errors, errors
    page.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"])
    capture(browser, "desktop", 1440, 1000)
    capture(browser, "mobile", 390, 844)
    browser.close()
