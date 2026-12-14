"""Records real screen clips of the running app with Playwright (1500x850), with a visible cursor. python3 video/cap.py <scene>"""
import sys, os, time, shutil
from playwright.sync_api import sync_playwright
OUT = "/private/tmp/claude-501/s/186459126389/scratchpad/clips"; W, H = 1500, 850
CUR = """(()=>{const c=document.createElement('div');c.id='fakecur';c.style.cssText='position:fixed;left:0;top:0;width:26px;height:26px;z-index:99999;pointer-events:none;transition:none;transform:translate(-100px,-100px)';c.innerHTML='<svg width=26 height=26 viewBox="0 0 24 24"><path d="M3 2l7 19 3-8 8-3z" fill="#0e0e10" stroke="#fff" stroke-width="1.6"/></svg>';document.documentElement.appendChild(c);addEventListener('mousemove',e=>{c.style.transform=`translate(${e.clientX}px,${e.clientY}px)`},true)})()"""
def rec(name, dur, fn, url="http://localhost:8000/"):
    t0 = time.time(); shutil.rmtree(OUT + "/tmp_" + name, ignore_errors=True)
    with sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(viewport={"width": W, "height": H}, record_video_dir=OUT + "/tmp_" + name, record_video_size={"width": W, "height": H})
        pg = ctx.new_page(); pg.goto(url); pg.wait_for_timeout(600); pg.evaluate(CUR); pg.mouse.move(W // 2, H // 2)
        T0 = time.time()
        class C:  # helpers
            page = pg
            def at(s, t): d = t - (time.time() - T0); pg.wait_for_timeout(int(max(0, d) * 1000))
            def click(s, sel, steps=18):
                bx = pg.locator(sel).first.bounding_box(); pg.mouse.move(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2, steps=steps); pg.wait_for_timeout(120); pg.mouse.down(); pg.mouse.up()
            def type(s, sel, text, delay=55): s.click(sel); pg.keyboard.type(text, delay=delay)
        fn(C()); rest = dur - (time.time() - T0)
        if rest > 0: pg.wait_for_timeout(int(rest * 1000))
        ctx.close(); b.close()
    import glob; f = glob.glob(OUT + "/tmp_" + name + "/*.webm")[0]; shutil.move(f, OUT + f"/{name}.webm"); shutil.rmtree(OUT + "/tmp_" + name); print(name, "ok", round(time.time() - t0, 1), "s")
SCENES = {}
def scene(f): SCENES[f.__name__] = f; return f
