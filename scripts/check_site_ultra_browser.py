from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path("artifacts/meshes-ultra")
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
    browser=p.chromium.launch(args=["--enable-webgl","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
    for name,size in (("desktop",{"width":1440,"height":1000}),("mobile",{"width":390,"height":844})):
        page=browser.new_page(viewport=size,device_scale_factor=1,is_mobile=name=="mobile",has_touch=name=="mobile")
        errors=[]; requests=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("request",lambda r: requests.append(r.url))
        page.goto("http://127.0.0.1:8765/explore.html",timeout=120000)
        scene=page.locator('[data-scene="original"]')
        surface=scene.get_by_role("button",name="Surface",exact=True)
        surface.wait_for(timeout=180000)
        assert scene.get_attribute("data-render-mode")=="smooth"
        assert not any("/meshes_ultra/ultra/" in u or "overview_smooth.glb" in u for u in requests)
        scene.scroll_into_view_if_needed()
        scene.screenshot(path=str(out/f"{name}-overview.png"),timeout=120000)
        surface.click()
        if name=="mobile":
            scene.get_by_role("button",name="Surface options").click()
        toggle=scene.get_by_role("button",name="LOD 3 overview (11.4 MiB)")
        toggle.click()
        page.wait_for_function("document.querySelector('[data-scene=original]').dataset.smoothSurfaces==='true'",timeout=180000)
        scene.screenshot(path=str(out/f"{name}-smooth-surfaces.png"),timeout=120000)
        neuron=page.evaluate("""async()=>{const m=await(await fetch('data/anatomy/mcns/meshes/manifest.json')).json();return String(m.hd.files.EPG.ids[0]);}""")
        search=page.locator('[data-neuron-search]')
        search.fill(neuron);search.press("Enter");search.blur()
        page.wait_for_function("(id)=>document.querySelector('[data-scene=original]').dataset.ultraNeuron===id",arg=neuron,timeout=180000)
        scene.scroll_into_view_if_needed()
        box=scene.locator("canvas").bounding_box()
        page.mouse.move(box["x"]+box["width"]/2,box["y"]+box["height"]/2)
        page.mouse.wheel(0,-300)
        page.wait_for_timeout(700)
        scene.screenshot(path=str(out/f"{name}-ultra.png"),timeout=120000)
        assert sum(u.endswith('/ultra/'+neuron+'.glb') for u in requests)==1
        assert not errors,errors
        page.close()
    browser.close()
