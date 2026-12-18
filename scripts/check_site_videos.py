"""Verify the existing video facades, keyboard interaction and responsive layout."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:8765/"
out = Path("artifacts/site-videos")
videos = json.loads(Path("site/data/videos.json").read_text())
live = [v for v in videos if v["status"] == "live"]
parser = argparse.ArgumentParser()
parser.add_argument("--offline", action="store_true", help="Exercise image fallbacks without network access")
offline = parser.parse_args().offline


def check_page(browser, name, width, columns, home=False):
    page = browser.new_page(viewport={"width": width, "height": 1050 if width > 800 else 844},
                            reduced_motion="reduce", is_mobile=columns == 1, has_touch=columns == 1)
    errors, embeds, requests = [], [], []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def embed(route):
        embeds.append(route.request.url)
        route.fulfill(content_type="text/html", body="<title>Embed request intercepted</title>")

    def thumbnails(route):
        path = urlparse(route.request.url).path
        requests.append(path)
        # Missing images sometimes arrive as a successful 120px placeholder.
        if path.endswith("maxresdefault.jpg"):
            return route.fulfill(status=404, body="")
        size = 480 if path.endswith("hqdefault.jpg") else 120
        route.fulfill(content_type="image/svg+xml",
                      body=f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="270"/>')

    page.route("https://www.youtube-nocookie.com/**", embed)
    if offline:
        page.route("https://i.ytimg.com/**", thumbnails)
    page_name = "index" if home else "videos"
    page.goto(base + page_name + ".html", wait_until="domcontentloaded")
    section = page.locator("#home-video" if home else "#videos-series")
    section.locator("button[data-play-video]").first.wait_for()
    expected = live[:1] if home else live
    players = section.locator(".video-player")
    assert players.count() == len(expected)
    assert not embeds and not page.locator("iframe").count()
    if home:
        page.locator(".hero .scene[data-first-frame=true]").wait_for()
        page.locator(".viewer-placeholder").wait_for(state="detached")
        page.locator("#home-metrics article").first.wait_for()
        assert section.locator('a[href="videos.html"]').count() == 1
    else:
        assert section.locator(".video-num").all_text_contents() == [f"Part {v['n']}" for v in videos]
        assert section.locator(".badge-coming").count() == len(videos) - len(live)
        assert section.evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == columns
    for i, video in enumerate(expected):
        player = players.nth(i)
        assert player.get_attribute("data-video-id") == video["youtube"]
        assert player.get_by_role("button", name="Play " + video["title"], exact=True).count() == 1
        box = player.bounding_box()
        assert box["width"] < (800 if home else 610)
        assert abs(box["width"] / box["height"] - 16/9) < .02
        player.scroll_into_view_if_needed()
        page.wait_for_function("img => img.complete && img.naturalWidth > 120",
                               arg=player.locator("img").element_handle())
        pixels = player.locator("img").evaluate("img => img.naturalWidth")
        print(name, page_name, video["n"], "thumbnail pixels", pixels, flush=True)
        assert pixels > 120
        if offline:
            vid = video["youtube"]
            assert [r.split("/")[-1] for r in requests if vid in r] == [
                "maxresdefault.webp", "maxresdefault.jpg", "sddefault.jpg", "hqdefault.jpg"]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("scrollTo(0,0)")
    if not offline and name != "tablet":
        page.screenshot(path=out / f"{page_name}-{name}.png", full_page=True)
    for i, video in enumerate(expected):
        player = players.nth(i)
        button = player.locator("button")
        if i == 0:
            button.click()
        else:
            button.press("Enter" if i == 1 else "Space")
        frame = player.locator("iframe")
        frame.wait_for()
        assert frame.get_attribute("title") == video["title"]
        src = f"https://www.youtube-nocookie.com/embed/{video['youtube']}?autoplay=1&rel=0"
        assert frame.get_attribute("src") == src
        assert page.evaluate("document.activeElement.tagName") == "IFRAME"
    assert not errors, errors
    page.close()


if not offline:
    out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"])
    for device in [("desktop", 1440, 3), ("tablet", 820, 2), ("mobile", 390, 1)]:
        check_page(browser, *device)
        if device[0] != "tablet":
            check_page(browser, *device, home=True)
    browser.close()
