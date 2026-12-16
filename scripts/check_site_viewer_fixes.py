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
            return d.ultraNeuron==='14507' || d.hdNeuron==='14507' ||
                (d.ultraError==='14507' && !d.detailTier);
        }""",timeout=180000)
        badge=scene.locator(".ultra-status")
        rejected_overlap=scene.get_attribute("data-ultra-overlap")
        overlap=scene.get_attribute("data-detail-overlap")
        tier=scene.get_attribute("data-detail-tier")
        edge_ratio=scene.get_attribute("data-detail-edge-ratio")
        print(f"{name}: 14507 tier={tier}, accepted IoU={overlap}, rejected/ultra IoU={rejected_overlap}, edge ratio={edge_ratio}, status={badge.inner_text()}",flush=True)
        assert badge.bounding_box()["height"]<36
        scene.scroll_into_view_if_needed()
        scene.screenshot(path=str(out/f"{name}-14507-{tier or 'rejected-overview'}.png"),timeout=120000)
        # A bad ultra mesh must not be relabelled as accepted. For the shipped
        # corrupted 14507 asset, require genuine aligned HD rather than merely
        # allowing the overview or lowering the 90% acceptance threshold.
        if tier=="hd":
            assert scene.get_attribute("data-hd-neuron")=="14507"
            assert scene.get_attribute("data-ultra-neuron") is None
            assert scene.get_attribute("data-ultra-error")=="14507"
            assert rejected_overlap is not None and float(rejected_overlap)<=.9
            assert badge.inner_text()=="HD detail · 14507 (ultra rejected)"
        elif tier=="ultra":
            assert scene.get_attribute("data-ultra-neuron")=="14507"
            assert badge.inner_text()=="Ultra detail · 14507"
        else:
            failures.append(f"{name}: no validated detail for 14507; rejected IoU={rejected_overlap}")
        if overlap is None or float(overlap)<=.9 or edge_ratio is None or float(edge_ratio)>3:
            failures.append(f"{name}: displayed detail failed geometry QA; IoU={overlap}, ratio={edge_ratio}")
        assert not errors,errors
        page.close()
    browser.close()

assert not failures, '\n'.join(failures)
