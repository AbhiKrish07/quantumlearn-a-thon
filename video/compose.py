"""Builds video/qubit_research_vo.mp4: real screen recordings of the app (cap.py) in a window frame, kinetic scenes from film.html, the voice-over, and synthesized SFX/music.
python3 video/compose.py [seconds]"""
import sys, os, io, glob, json, math, numpy as np, av, wave
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from playwright.sync_api import sync_playwright
H = os.path.dirname(os.path.abspath(__file__)); CL = "/private/tmp/claude-501/s/186459126389/scratchpad/clips/"; FPS = 30; SR = 44100
VOICE = glob.glob("/Users/abhivalo360gmail.com/Downloads/ElevenLabs_2026-12-14*.mp3")[0]
BG = (245, 245, 242); LIME = (205, 242, 79); TOTAL = 95.6
FB = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
def font(sz): return ImageFont.truetype(FB, sz)
eo = lambda x: 1 - (1 - max(0, min(1, x))) ** 3
sp = lambda x: 1 if x >= 1.5 else 1 - math.exp(-7 * max(0, x)) * math.cos(10 * max(0, x))
# name, start, end, kind, source, clip-time-origin (voice time at which clip's rec t=0 occurs), captions [(time, text)]
SC = [("hook", 0, 7.1, "film", 0, 0, []),
      ("conv", 7.1, 36.68, "clip", "conv", 7.1, [(7.1, "Ask a real question."), (14.26, "Every claim points to a paper."), (27.16, "It checks its own answer.")]),
      ("sim", 36.68, 53.18, "clip", "sim", 36.68, [(36.68, "Reproduce it. Build, then run.")]),
      ("adv", 53.18, 60.44, "clip", "adv", 53.18, [(53.18, "Measure the advantage.")]),
      ("rev", 60.44, 68.98, "clip", "rev", 60.44, [(60.44, "Review a draft against real papers.")]),
      ("ws", 68.98, 76.74, "clip", "ws", 68.98, [(68.98, "A workspace, not a chat box.")]),
      ("proof", 76.74, 92.5, "film", 7, 0, []),
      ("end", 92.5, TOTAL, "film", 8, 0, [])]
class Clip:
    def __init__(s, name):
        s.c = av.open(CL + name + ".webm"); s.it = s.c.decode(video=0); s.cur = next(s.it); s.nxt = next(s.it, None); s.lead = 0
        # lead = time before the page is painted (white frames), plus the 1.4 s that cap.py spends loading before its own clock starts
        c2 = av.open(CL + name + ".webm"); L = 0
        for f in c2.decode(video=0):
            a = np.asarray(f.to_image().resize((60, 34))).mean()
            if a < 250: L = f.time; break
        s.lead = L + .7
    def at(s, t):
        while s.nxt is not None and s.nxt.time <= t: s.cur = s.nxt; s.nxt = next(s.it, None)
        return s.cur.to_image()
def mask(w, h, r):
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255); return m
WM = mask(1500, 850, 22)
SH = Image.new("RGBA", (1560, 910), (0, 0, 0, 0)); ImageDraw.Draw(SH).rounded_rectangle((30, 40, 1530, 890), 26, fill=(0, 0, 0, 38)); SH = SH.filter(ImageFilter.GaussianBlur(22))
def headline(base, text, u):
    f = font(64); x = 210; words = text.split(); band = Image.new("RGBA", (1700, 110), (0, 0, 0, 0)); d = ImageDraw.Draw(band)
    for i, w in enumerate(words):
        p = eo((u - i * .08) / .55); d.text((x - 210, 8 + (1 - p) * 100), w, font=f, fill=(14, 14, 16, 255)); x += d.textlength(w + " ", font=f)
    base.paste(band, (210, 38), band)
def window(base, clip_frame, ls):
    p = sp(ls / .7); s = .93 + .07 * min(1.0, p); a = min(1, ls / .25)
    fr = clip_frame.convert("RGB").resize((1500, 850)); w, h = int(1500 * s), int(850 * s)
    cx, cy = 960, 190 + 425 + (1 - min(1, p)) * 50 + 20; fr = fr.resize((w, h)); m = mask(w, h, 22)
    sh = SH.resize((int(1560 * s), int(910 * s))); base.paste(sh, (int(cx - 780 * s), int(cy - 425 * s - 30 * s)), sh)
    base.paste(fr, (int(cx - w / 2), int(cy - h / 2)), m)
def render(limit=None):
    clips = {}; last_frame = None
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1920, "height": 1080}); pg.goto("file://" + H + "/film.html"); pg.wait_for_timeout(500)
        pg.evaluate("window.NOFLOOD=true;setDur([7.1,0,0,0,0,0,0,15.76,3.1])"); ST = pg.evaluate("ST")
        out = av.open(H + "/silent_vo.mp4", "w"); st = out.add_stream("libx264", rate=FPS); st.width, st.height, st.pix_fmt = 1920, 1080, "yuv420p"; st.options = {"crf": "17", "preset": "medium"}
        n = int((limit or TOTAL) * FPS)
        for f in range(n):
            t = f / FPS; sc = next(s for s in SC if s[1] <= t < s[2]) if t < SC[-1][2] else SC[-1]; name, a, b2, kind, src, org, caps = sc; u = t - a
            if kind == "film":
                pg.evaluate(f"seek({ST[src] + min(u, (b2 - a) - .02)})"); im = Image.open(io.BytesIO(pg.screenshot(type="png"))).convert("RGB")
            else:
                if src not in clips: clips[src] = Clip(src)
                cl = clips[src]; cf = cl.at(cl.lead + (t - org)); im = Image.new("RGB", (1920, 1080), BG)
                cur = [c for c in caps if c[0] <= t][-1]; headline(im, cur[1], t - cur[0]); window(im, cf, t - a if name != "conv" or True else 0)
            # camera push 1.0 -> 1.04 across each scene
            k = 1 + .04 * min(1, u / (b2 - a))
            if kind == "clip" and k > 1.0005: w2, h2 = int(1920 / k), int(1080 / k); im = im.crop(((1920 - w2) // 2, (1080 - h2) // 2, (1920 + w2) // 2, (1080 + h2) // 2)).resize((1920, 1080), Image.BILINEAR)
            # lime flood between scenes
            for s in SC[1:]:
                tb = s[1]
                if tb - .38 <= t < tb: r = eo((t - (tb - .38)) / .38) ** 1 * 2300
                elif tb <= t < tb + .38: r = (1 - eo((t - tb) / .38)) * 2300
                else: continue
                ImageDraw.Draw(im).ellipse((960 - r, 540 - r, 960 + r, 540 + r), fill=LIME)
            for pk in st.encode(av.VideoFrame.from_image(im)): out.mux(pk)
            if f % 150 == 0: print("frame", f, flush=True)
        for pk in st.encode(): out.mux(pk)
        out.close(); b.close()
    return n / FPS
def audio(dur):
    nn = int(dur * SR); y = np.zeros(nn)
    def add(at, s, g=1.0):
        i = int(at * SR)
        if 0 <= i < nn: e = min(nn, i + len(s)); y[i:e] += s[: e - i] * g
    def mix(a, b2): m = np.zeros(max(len(a), len(b2))); m[:len(a)] += a; m[:len(b2)] += b2; return m
    def tone(fq, d, dec=8): x = np.arange(int(d * SR)) / SR; return np.sin(2 * np.pi * fq * x) * np.exp(-dec * x)
    def noise(d, dec=6, lp=.2): x = np.random.RandomState(2).randn(int(d * SR)); k = int(1 / lp); x = np.convolve(x, np.ones(k) / k, "same"); return x * np.exp(-dec * np.arange(len(x)) / SR)
    click = lambda: mix(tone(1800, .03, 120), noise(.02, 200, .5) * .5); pop = lambda: mix(tone(620, .12, 30), tone(1240, .08, 40) * .4)
    chime = lambda: mix(mix(tone(880, .6, 6), tone(1320, .6, 7) * .6), tone(1760, .5, 8) * .3)
    whoosh = lambda d=.45: noise(d, 3, .05) * np.sin(np.linspace(0, np.pi, int(d * SR))) * 1.4; thump = lambda: mix(tone(55, .35, 9) * 1.4, tone(110, .15, 25))
    for s in SC[1:]: add(s[1] - .38, whoosh(), .35); add(s[1], thump(), .6)
    for i in range(36): add(7.1 + .8 + i * .062, click(), .22)                      # typing the question
    add(7.1 + 6.2, pop(), .45)
    for t0 in (36.68 + 1.9, 36.68 + 3.6, 36.68 + 5.2, 36.68 + 6.9, 36.68 + 7.6): add(t0, pop(), .4)
    for t0 in (36.68 + 8.6, 36.68 + 10.4, 36.68 + 12.3): add(t0, click(), .4)
    for i in range(10): add(53.18 + 1 + i * .06, click(), .22)
    add(53.18 + 3.9, chime(), .35); add(60.44 + 1.6, click(), .4); add(60.44 + 2.2, chime(), .35)
    for i in range(18): add(68.98 + 4.5 + i * .07, click(), .2)
    add(68.98 + 6.4, pop(), .4); add(76.74 + 3, chime(), .35); add(92.5 + .6, chime(), .5)
    for bt in np.arange(0, dur, .5): add(bt, tone(70, .12, 40), .09)
    t = np.arange(nn) / SR; y += (np.sin(2 * np.pi * 110 * t) + np.sin(2 * np.pi * 165 * t) + np.sin(2 * np.pi * 220.5 * t)) * .008
    c = av.open(VOICE); v = np.concatenate([fr.to_ndarray().reshape(-1) for fr in c.decode(audio=0)]).astype(float)
    if abs(v).max() > 2: v /= 32768
    v = v / abs(v).max() * .9; y = y * .8; y[: len(v)] += v[: nn]
    y = np.tanh(y * 1.1) * .92; w = wave.open(H + "/audio_vo.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype("<i2").tobytes()); w.close()
def mux(out_name):
    v = av.open(H + "/silent_vo.mp4"); a = av.open(H + "/audio_vo.wav"); o = av.open(H + "/" + out_name, "w")
    vs = o.add_stream_from_template(v.streams.video[0]); as_ = o.add_stream("aac", rate=SR); as_.layout = "mono"
    for pk in v.demux(v.streams.video[0]):
        if pk.dts is None: continue
        pk.stream = vs; o.mux(pk)
    for fr in a.decode(a.streams.audio[0]):
        for pk in as_.encode(fr): o.mux(pk)
    for pk in as_.encode(): o.mux(pk)
    o.close()
if __name__ == "__main__":
    lim = float(sys.argv[1]) if len(sys.argv) > 1 else None; d = render(lim); audio(d); mux("qubit_research_vo.mp4" if not lim else "preview_vo.mp4"); print("done", d)
