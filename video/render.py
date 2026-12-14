"""Renders film.html to video/qubit_research.mp4 (1920x1080, 30fps) with synthesized sound. python3 video/render.py [seconds]
Frames come from Playwright screenshots of seek(t); audio is synthesized with numpy; PyAV encodes H.264 + AAC."""
import sys, os, io, numpy as np, av, wave
from playwright.sync_api import sync_playwright
H = os.path.dirname(os.path.abspath(__file__)); FPS = 30; SR = 44100
def render(limit=None):
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1920, "height": 1080}); pg.goto("file://" + H + "/film.html"); pg.wait_for_timeout(500)
        dur = pg.evaluate("DUR"); dur = min(dur, limit) if limit else dur
        out = av.open(H + "/silent.mp4", "w"); st = out.add_stream("libx264", rate=FPS); st.width, st.height, st.pix_fmt = 1920, 1080, "yuv420p"; st.options = {"crf": "18", "preset": "medium"}
        from PIL import Image
        for f in range(int(dur * FPS)):
            pg.evaluate(f"seek({f / FPS})"); im = Image.open(io.BytesIO(pg.screenshot(type="png"))).convert("RGB")
            for pk in st.encode(av.VideoFrame.from_image(im)): out.mux(pk)
            if f % 120 == 0: print("frame", f, flush=True)
        for pk in st.encode(): out.mux(pk)
        out.close(); b.close()
    return dur
def audio(dur):
    n = int(dur * SR); y = np.zeros(n); t = np.arange(n) / SR
    def add(at, s, g=1.0):
        i = int(at * SR)
        if i < n: e = min(n, i + len(s)); y[i:e] += s[: e - i] * g
    def tone(f, d, dec=8, kind="sin"):
        x = np.arange(int(d * SR)) / SR; w = np.sin(2 * np.pi * f * x) if kind == "sin" else np.sign(np.sin(2 * np.pi * f * x)) * .4
        return w * np.exp(-dec * x)
    def noise(d, dec=6, lp=.2):
        x = np.random.RandomState(1).randn(int(d * SR)); k = int(1 / lp); x = np.convolve(x, np.ones(k) / k, "same"); return x * np.exp(-dec * np.arange(len(x)) / SR)
    def mix(a, b): m = np.zeros(max(len(a), len(b))); m[:len(a)] += a; m[:len(b)] += b; return m
    click = lambda: mix(tone(1800, .03, 120), noise(.02, 200, .5) * .5)
    whoosh = lambda d=.5: noise(d, 3, .05) * np.sin(np.linspace(0, np.pi, int(d * SR))) * 1.4
    pop = lambda: mix(tone(620, .12, 30), tone(1240, .08, 40) * .4)
    chime = lambda: mix(mix(tone(880, .6, 6), tone(1320, .6, 7) * .6), tone(1760, .5, 8) * .3)
    thump = lambda: mix(tone(55, .35, 9) * 1.4, tone(110, .15, 25))
    starts = [0, 6, 16, 24, 37, 45, 55, 65, 75]
    for k, s in enumerate(starts):
        add(max(0, s - .35), whoosh(.4), .5); add(s, thump(), .9)
    for i in range(int(2.4 * 17 * 0 + 52)): add(2.4 + i / 17, click(), .35)          # typing in scene 1
    for k in (0, 1, 2): add(24 + 1 + k * 1.1, pop(), .6)                          # gates placed
    for t0 in (24 + 4.6, 45 + 1.4, 45 + 2.6, 45 + 3.8, 45 + 5.0, 55 + 3.4): add(t0, pop(), .5)
    for t0 in (10, 16 + 5.6, 37 + 5.6, 45 + 6.4, 76): add(t0, chime(), .5)
    for b in np.arange(0, dur, .5): add(b, tone(70, .12, 40), .25)                       # 120 BPM kick, quiet bed
    for b in np.arange(.25, dur, .5): add(b, noise(.04, 90, .3), .06)
    pad = (np.sin(2 * np.pi * 110 * t) + np.sin(2 * np.pi * 165 * t) + np.sin(2 * np.pi * 220.5 * t)) * .02 * (1 + .3 * np.sin(2 * np.pi * .25 * t)); y += pad
    y = np.tanh(y * 1.2) * .8; w = wave.open(H + "/audio.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype("<i2").tobytes()); w.close()
def mux():
    v = av.open(H + "/silent.mp4"); a = av.open(H + "/audio.wav"); o = av.open(H + "/qubit_research.mp4", "w")
    vs = o.add_stream_from_template(v.streams.video[0]); as_ = o.add_stream("aac", rate=SR); as_.layout = "mono"
    for pk in v.demux(v.streams.video[0]):
        if pk.dts is None: continue
        pk.stream = vs; o.mux(pk)
    for fr in a.decode(a.streams.audio[0]):
        for pk in as_.encode(fr): o.mux(pk)
    for pk in as_.encode(): o.mux(pk)
    o.close()
if __name__ == "__main__":
    d = render(float(sys.argv[1]) if len(sys.argv) > 1 else None); audio(d); mux(); print("done", d, "s ->", H + "/qubit_research.mp4")
