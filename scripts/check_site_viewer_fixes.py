from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path("artifacts/site-viewer-fixes")
out.mkdir(parents=True,exist_ok=True)
failures=[]
with sync_playwright() as p:
    browser=p.chromium.launch(args=["--enable-webgl","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
    for name,size in (("desktop",{"width":1440,"height":1000}),("mobile",{"width":390,"height":844})):
        page=browser.new_page(viewport=size,device_scale_factor=1,is_mobile=name=="mobile",has_touch=name=="mobile",reduced_motion="reduce")
        errors=[];page.on("pageerror",lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8765/index.html",wait_until="commit")
        page.wait_for_timeout(500)
        hero=page.locator(".hero .scene")
        assert hero.locator("img").count()==0
        page.screenshot(path=str(out/f"{name}-home-0.5s.png"),timeout=180000)
        page.wait_for_timeout(2500)
        assert hero.locator("img").count()==0
        page.screenshot(path=str(out/f"{name}-home-3s.png"),timeout=180000)
        hero.locator("canvas").wait_for(timeout=180000)
        page.wait_for_function("document.querySelector('.hero .scene').dataset.firstFrame==='true'",timeout=180000)
        assert hero.locator(".viewer-placeholder").count()==0
        page.goto("http://127.0.0.1:8765/explore.html")
        scene=page.locator('[data-scene="original"]')
        surface=scene.get_by_role("button",name="Surface",exact=True)
        surface.wait_for(timeout=180000);surface.click()
        search=page.locator('[data-neuron-search]')
        search.fill("14507");search.press("Enter");search.blur()
        page.wait_for_function("""() => {
            const d=document.querySelector('[data-scene=original]').dataset;
            return d.ultraNeuron==='14507' || d.ultraError==='14507';
        }""",timeout=180000)
        badge=scene.locator(".ultra-status")
        overlap=scene.get_attribute("data-ultra-overlap")
        active=scene.get_attribute("data-ultra-neuron")=="14507"
        print(f"{name}: 14507 active={active}, world-box IoU={overlap}, status={badge.inner_text()}",flush=True)
        assert badge.bounding_box()["height"]<36
        scene.scroll_into_view_if_needed()
        suffix="ultra" if active else "rejected-overview"
        scene.screenshot(path=str(out/f"{name}-14507-{suffix}.png"),timeout=120000)
        if not active or overlap is None or float(overlap)<=.9:
            failures.append(f"{name}: 14507 ultra mesh rejected; IoU={overlap}")
        else:
            assert badge.inner_text()=="Ultra detail · 14507"
        assert not errors,errors
        page.close()
    browser.close()

assert not failures, '\n'.join(failures)
