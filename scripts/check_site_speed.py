"""Cold Chromium Slow 4G measurements. Run against a static server serving site/."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8765/")
parser.add_argument("--label", default="after")
parser.add_argument("--baseline", action="store_true")
parser.add_argument("--device", choices=["desktop", "mobile"])
args = parser.parse_args()
out = Path("artifacts/site-speed")
out.mkdir(parents=True, exist_ok=True)


def measure(browser, name, width, height):
    mobile = name == "mobile"
    page = browser.new_page(viewport=dict(width=width, height=height), is_mobile=mobile,
                            has_touch=mobile, reduced_motion="reduce")
    page.set_default_timeout(300_000)
    cdp = page.context.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
    cdp.send("Network.emulateNetworkConditions", dict(
        offline=False, latency=150, downloadThroughput=200_000, uploadThroughput=93_750,
        connectionType="cellular4g"))
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.add_init_script("""
        new MutationObserver(() => {
          const scene = document.querySelector('.hero .scene');
          if (window.first || !scene?.dataset.firstFrame) return;
          window.first = performance.now();
          window.initial = [...performance.getEntriesByType('navigation'),
            ...performance.getEntriesByType('resource')].filter(e => e.responseEnd <= first);
        }).observe(document, {subtree:true, attributes:true, attributeFilter:['data-first-frame']});
    """)
    page.goto(args.url + "index.html", wait_until="commit")
    page.wait_for_function("window.first > 0")
    result = page.evaluate("""() => ({ms: first, bytes: initial.reduce((s,e)=>s+e.transferSize,0),
         resources: initial.map(e=>[e.name,e.transferSize])})""")
    print(name, args.label, result, flush=True)
    if not args.baseline:
        assert page.locator('.anatomy-preview').count() == 1
        assert any('hero_front.jpg' in url for url, _ in result['resources'])
        assert not any('.ctsk' in url for url, _ in result['resources'])
    page.screenshot(path=out / f"{args.label}-{name}-first.png")
    if args.baseline:
        page.wait_for_function("document.querySelector('.hero .scene').dataset.meshReady === 'true'")
    else:
        page.wait_for_function("document.querySelector('.hero .scene').dataset.tubesReady === 'true'")
        page.wait_for_function('''() => {
            const scene = document.querySelector('.hero .scene');
            return scene.dataset.fullFrame && Number(scene.dataset.tubeCount)>0;
        }''')
        assert not page.locator('.anatomy-preview').count()
    page.wait_for_load_state('networkidle')
    page.screenshot(path=out / f"{args.label}-{name}-full.png")
    entries = "performance.getEntriesByType('resource').reduce((s,e)=>s+e.transferSize,0)"
    total = page.evaluate("performance.getEntriesByType('navigation')[0].transferSize+" + entries)
    total += sum(worker.evaluate(entries) for worker in page.workers)
    print(name, "page and worker bytes", total, flush=True)
    if not args.baseline:
        assert total < 4_000_000, total
        urls = page.evaluate("performance.getEntriesByType('resource').map(e=>e.name)")
        assert any(url.endswith('.ctsk.gz') for url in urls)
        assert sum('/regions/' in url and url.endswith('.glb') for url in urls) == 4
        assert not any(url.endswith(('.obj','.ctsk','/three.module.js')) for url in urls)
    assert not errors, errors
    page.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"])
    for device in [('desktop', 1440, 1000), ('mobile', 390, 844)]:
        if not args.device or args.device == device[0]:
            measure(browser, *device)
    browser.close()
