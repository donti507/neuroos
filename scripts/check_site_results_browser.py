"""Playwright smoke test and screenshots of the actual static Results page."""
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("artifacts/site-results")
out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    for name, size in (("desktop", {"width": 1440, "height": 1000}),
                       ("mobile", {"width": 390, "height": 844})):
        page = browser.new_page(viewport=size, device_scale_factor=1)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto("http://127.0.0.1:8765/results.html")
        page.locator("#l4-content").wait_for(state="visible")
        assert page.locator("#condition-table tbody tr").count() == 3
        assert page.locator("#replication-table tbody tr").count() == 2
        assert page.locator("#loss-chart polyline").count() == 2
        assert page.locator("#loss-chart .loss-x-tick").evaluate_all("""nodes => {
            const boxes = nodes.map(n => n.getBoundingClientRect());
            return boxes.every((b, i) => i === 0 || boxes[i-1].right <= b.left);
        }""")
        assert "EXPERIMENTAL" in page.locator(".l4-banner").inner_text()
        assert "DNge031" in page.locator("#replication-table").inner_text()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        page.screenshot(path=str(out / f"{name}.png"), full_page=True)
        if name == "mobile":
            page.get_by_role("button", name="Menu").click()
            assert page.locator('#primary-nav a[href="results.html"]').is_visible()
        page.get_by_role("button", name="Dark mode").click()
        assert page.locator("html").get_attribute("data-theme") == "light"
        page.close()
    browser.close()
