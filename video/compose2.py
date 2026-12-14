"""Long film (about 3:22): trailer with the voice-over, then a full feature tour. Smooth float-affine camera, frame blending, varied push/cover transitions (no flashes).
python3 video/compose2.py [seconds]   (uses voice_part2.mp3 for the tour if you record it)"""
import sys, os, io, glob, math, numpy as np, av, wave
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from playwright.sync_api import sync_playwright
H = os.path.dirname(os.path.abspath(__file__)); CL = "/private/tmp/claude-501/s/186459126389/scratchpad/clips/"; FPS = 30; SR = 44100
VOICE = glob.glob("/Users/abhivalo360gmail.com/Downloads/ElevenLabs_2026-12-14*.mp3")[0]; VOICE2 = H + "/voice_part2.mp3"
BG = (245, 245, 242); INK = (14, 14, 16); MUT = (118, 118, 126); LIME = (205, 242, 79)
FB = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"; FR = "/System/Library/Fonts/Supplemental/Arial.ttf"
F = {}
def font(sz, bold=True):
    k = (sz, bold)
    if k not in F: F[k] = ImageFont.truetype(FB if bold else FR, sz)
    return F[k]
cl = lambda x: max(0.0, min(1.0, x)); eo = lambda x: 1 - (1 - cl(x)) ** 3
eio = lambda x: (lambda x: 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2)(cl(x))
ss = lambda x: (lambda x: x * x * (3 - 2 * x))(cl(x))
WIN = (210, 170, 1500, 850)    # x, y, w, h of the app window in the 1920x1080 frame
# (name, start, end, kind, src, headline items [(t, text)], camera keys [(t, cx, cy, zoom)] in clip px, chapter, subtitles [(t, text)], sfx [(t, kind)])
T = lambda *a: list(a)
SC = [
 ("hook", 0, 7.1, "film", 0, [], [], "", [], []),
 ("conv", 7.1, 36.68, "clip", "conv", [(0, "Ask a real question."), (7.16, "Every claim points to a paper."), (20.06, "It checks its own answer.")],
   [(0, 750, 420, 1.0), (.8, 880, 400, 1.55), (6.5, 880, 400, 1.55), (8.5, 1150, 330, 1.25), (14, 1150, 450, 1.4), (22, 1150, 450, 1.3), (25, 1150, 200, 1.5), (29, 1150, 250, 1.4)], "01  Research", [], []),
 ("sim", 36.68, 53.18, "clip", "sim", [(0, "Reproduce it. Build, then run.")],
   [(0, 700, 400, 1.0), (1.2, 420, 280, 1.7), (7.5, 420, 280, 1.7), (9, 750, 520, 1.45), (12, 750, 520, 1.45), (14, 750, 420, 1.2)], "02  Simulator", [], []),
 ("adv", 53.18, 60.44, "clip", "adv", [(0, "Measure the advantage.")], [(0, 880, 420, 1.0), (.8, 880, 420, 1.5), (3.6, 880, 420, 1.5), (5, 1100, 260, 1.55)], "03  Experiments", [], []),
 ("rev", 60.44, 68.98, "clip", "rev", [(0, "Review a draft against real papers.")], [(0, 700, 400, 1.0), (2, 700, 330, 1.35), (6, 750, 560, 1.4)], "04  Review", [], []),
 ("ws", 68.98, 76.74, "clip", "ws", [(0, "A workspace, not a chat box.")], [(0, 700, 400, 1.0), (3.4, 110, 330, 1.9), (6, 110, 330, 1.9), (6.8, 1100, 330, 1.25)], "05  Workspace", [], []),
 ("proof", 76.74, 92.5, "film", 7, [], [], "06  Proof", [], []),
 ("title", 92.5, 96.5, "title", 0, [], [], "", [], []),
 ("cmds", 96.5, 109.7, "clip", "cmds", [(0, "One box. Every tool.")], [(0, 880, 400, 1.0), (1, 880, 330, 1.7), (9.5, 880, 330, 1.7)], "07  Slash commands",
   [(0, "Everything starts in one box."), (2.6, "Type a slash for the whole toolkit."), (9.8, "Plain messages are a conversation. Agents run on request.")], [], .85),
 ("agentrun", 109.7, 127.4, "clip", "agentrun", [(0, "Watch the agents work.")], [(0, 750, 400, 1.0), (3.5, 480, 300, 1.7), (9, 480, 300, 1.7), (11, 1150, 400, 1.35)], "08  /agent  /orchestrate",
   [(0, "/agent picks the workflow for you."), (5, "/orchestrate: planner, parallel researchers, supervisor, second-model check."), (13, "You watch every step, then read the report.")], [], 1.0),
 ("simtabs", 127.4, 145.5, "clip", "simtabs", [(0, "Describe it. Learn it. Optimize it.")], [(0, 750, 380, 1.0), (2, 740, 330, 1.45), (8, 740, 400, 1.45), (14, 740, 380, 1.35)], "09  Simulator modes",
   [(0, "Four modes: Build, Describe, Tutorials, Optimizer."), (8, "Tutorials show the state at every step."), (14, "The optimizer cuts CNOTs and proves the circuit is unchanged.")], [], 1.08),
 ("labhw", 145.5, 157.0, "clip", "labhw", [(0, "3D, Bloch spheres, Qiskit lab.")], [(0, 750, 420, 1.0), (3, 750, 500, 1.5), (7, 750, 420, 1.3), (11, 750, 320, 1.4)], "10  Lab and hardware",
   [(0, "See the circuit in 3D and each qubit on its Bloch sphere."), (4.5, "Route it onto a linear chip and run it with noise."), (8.5, "Emulator or real hardware, behind a confirmation.")], [], 1.45),
 ("libacct", 157.0, 166.0, "clip", "libacct", [(0, "Everything is saved.")], [(0, 700, 400, 1.0), (1, 600, 340, 1.35), (7, 700, 330, 1.3)], "11  Library and reports",
   [(0, "Every run is saved. Compare them side by side."), (4.5, "Export PDF or notebook, share a read-only link.")], [], 1.15),
 ("tour", 166.0, 170.0, "clip", "tour", [(0, "New here? Take the tour.")], [(0, 700, 400, 1.0), (1, 700, 420, 1.35)], "12  Guided tour", [(0, "Four clicks from question to review.")], [], 1.25),
 ("revauto", 170.0, 193.4, "clip", "revauto", [(0, "Review finds its own library.")], [(0, 700, 400, 1.0), (3, 700, 280, 1.35), (10, 750, 560, 1.4), (16, 750, 520, 1.4)], "13  Auto library",
   [(0, "No library to bring: it searches for papers on the topic."), (9, "Every claim checked, with quote, page and fix.")], [], .85),
 ("recap", 193.4, 199.5, "clip", "ws", [(0, "Rename. Share. Open beside the chat.")], [(0, 700, 400, 1.0), (1.4, 110, 330, 1.9), (4, 110, 330, 1.9), (4.8, 1100, 330, 1.25)], "14  Workspace", [(0, "Chats you can rename, simulators that open beside the conversation.")], [], 1.0),
 ("end", 199.5, 206, "film", 8, [], [], "", [], [])]

# ---- part 2 re-timed to the transcript of voice_part2.mp3 (faster-whisper timestamps; voice starts at 96.5 s) ----
V0 = 96.5
RT = {  # scene: (voice start, voice end, [(local t, subtitle)])
 "cmds":     (0.0, 16.0,  [(0, "Everything starts in one box."), (2.4, "Type a slash and you get the whole toolkit."), (10.4, "Plain messages are just a conversation. Agents run only when you ask.")]),
 "agentrun": (16.0, 34.9, [(0, "/agent picks the workflow for you."), (4.1, "/orchestrate: planner, parallel researchers, supervisor, second-model check."), (14.7, "You watch every step, then read the report.")]),
 "simtabs":  (34.9, 55.5, [(0, "Four modes: build by dragging gates."), (4.2, "Describe a circuit in words and the agent builds and checks it."), (8.1, "Tutorials walk through the classics step by step."), (13.9, "The optimizer cuts CNOTs, with proof the circuit is unchanged.")]),
 "labhw":    (55.5, 73.8, [(0, "See the circuit in 3D and every qubit on its Bloch sphere."), (4.8, "Route it onto a chip layout in the Qiskit lab."), (8.5, "Compare the cost and run it with noise."), (14.2, "Real hardware is there too, behind a confirmation.")]),
 "libacct":  (73.8, 85.2, [(0, "Every run is saved. Compare runs side by side."), (3.9, "Export a PDF or a notebook with the seed and versions."), (8.2, "Share a read-only link when you choose to.")]),
 "tour":     (85.2, 90.0, [(0, "New here? The guided tour walks the whole path in four clicks.")]),
 "revauto":  (90.0, 102.8, [(0, "Review no longer needs you to bring a library."), (3.0, "It searches for papers on the same topic."), (6.8, "Then checks every claim, with the quote, the page and a fix.")]),
}
_new = []
for sc in SC:
    sc = list(sc)
    if sc[0] in RT:
        v0, v1, subs = RT[sc[0]]; a, b = V0 + v0, V0 + v1; old = sc[2] - sc[1]; f = (b - a) / old
        sc[1], sc[2] = a, b
        sc[5] = [(t * f, x) for t, x in sc[5]]; sc[6] = [(t * f,) + tuple(k[1:]) for k, t in [(k, k[0]) for k in sc[6]]]; sc[8] = subs
        sc[10] = (sc[10] if len(sc) > 10 else 1.0) / f
    elif sc[0] == "recap": continue
    elif sc[0] == "end": sc[1] = V0 + 102.8; sc[2] = V0 + 110.0
    _new.append(tuple(sc))
SC = _new
# the end card should start where the last voice phrase begins
TOTAL = SC[-1][2]
TRANS = ["push_left", "cover_up", "push_up", "cover_right"]
class Clip:
    def __init__(s, name):
        s.name = name; s.c = av.open(CL + name + ".webm"); s.it = s.c.decode(video=0); s.cur = next(s.it); s.nxt = next(s.it, None); L = 0
        for f in av.open(CL + name + ".webm").decode(video=0):
            if np.asarray(f.to_image().resize((60, 34))).mean() < 250: L = f.time; break
        s.lead = L + .7; s.last = -1
    def at(s, t):
        if t < s.last: s.__init__(s.name)
        s.last = t
        while s.nxt is not None and s.nxt.time <= t: s.cur = s.nxt; s.nxt = next(s.it, None)
        a = s.cur.to_image()
        if s.nxt is not None and s.nxt.time - s.cur.time < .25:
            fr = cl((t - s.cur.time) / (s.nxt.time - s.cur.time))
            if .04 < fr: a = Image.blend(a, s.nxt.to_image(), fr)      # frame blending: smooth motion between recorded frames
        return a
def mask(w, h, r): m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255); return m
WM = mask(1500, 850, 22)
SHD = Image.new("RGBA", (1600, 960), (0, 0, 0, 0)); ImageDraw.Draw(SHD).rounded_rectangle((50, 70, 1550, 920), 26, fill=(0, 0, 0, 34)); SHD = SHD.filter(ImageFilter.GaussianBlur(24))
def cam_at(keys, u):
    if not keys: return 750, 425, 1.0
    if u <= keys[0][0]: return keys[0][1:]
    for a, b in zip(keys, keys[1:]):
        if u <= b[0]:
            e = ss((u - a[0]) / max(.001, b[0] - a[0])); z = math.exp(math.log(a[3]) * (1 - e) + math.log(b[3]) * e)
            return a[1] + (b[1] - a[1]) * e, a[2] + (b[2] - a[2]) * e, z
    return keys[-1][1:]
def window_layer(clipimg, keys, u, dur):
    """App window on warm white, camera = float affine (no integer rounding, so no jitter)."""
    base = Image.new("RGB", (1920, 1080), BG); base.paste(SHD, (WIN[0] - 50, WIN[1] - 70), SHD)
    base.paste(clipimg.convert("RGB").resize((1500, 850)), (WIN[0], WIN[1]), WM)
    cx, cy, z = cam_at(keys, u); z *= 1 + .02 * cl(u / max(1, dur))          # never still: a slow extra push
    fx, fy = WIN[0] + cx, WIN[1] + cy
    if z > 1.001:
        px = (z * fx - 960) / (z - 1) if abs(z - 1) > 1e-6 else 960; py = (z * fy - 560) / (z - 1)
        # output(x) = px + z (src - px)  =>  src = px + (x - px)/z
        a = 1 / z; c = px - px / z; e = 1 / z; f = py - py / z
        base = base.transform((1920, 1080), Image.AFFINE, (a, 0, c, 0, e, f), resample=Image.BICUBIC, fillcolor=BG)
    return base
def overlay(im, sc, u, t):
    name, a, b, kind, src, heads, keys, chap, subs, sfx = sc[:10]; d = ImageDraw.Draw(im)
    if kind == "clip":
        d.rectangle((0, 0, 1920, 128), fill=BG)
        if heads:
            cur = [h for h in heads if h[0] <= u][-1]; ph = u - cur[0]; band = Image.new("RGBA", (1500, 100), (0, 0, 0, 0)); bd = ImageDraw.Draw(band); x = 0
            for i, w in enumerate(cur[1].split()):
                p = eo((ph - i * .07) / .5); bd.text((x, 6 + (1 - p) * 90), w, font=font(60), fill=INK + (255,)); x += bd.textlength(w + " ", font=font(60))
            im.paste(band, (210, 30), band)
        if chap:
            tw = d.textlength(chap, font=font(24, False)); p = eo(u / .6); d.rounded_rectangle((1710 - tw - 44, 46 - (1 - p) * 40, 1710, 92 - (1 - p) * 40), 23, fill=(236, 236, 232)); d.text((1710 - tw - 22, 54 - (1 - p) * 40), chap, font=font(24, False), fill=MUT)
        d.rectangle((0, 1028, 1920, 1080), fill=BG)
        if subs:
            cs = [s for s in subs if s[0] <= u]
            if cs:
                s0 = cs[-1]; p = eo((u - s0[0]) / .4); txt = s0[1]; f2 = font(30, False); tw = d.textlength(txt, font=f2)
                d.text((960 - tw / 2, 1036 + (1 - p) * 26), txt, font=f2, fill=tuple(int(MUT[i] * p + BG[i] * (1 - p) * 0 + INK[i] * 0) for i in range(3)) if p < 1 else INK)
    d.rectangle((0, 1074, 1920 * cl(t / TOTAL), 1080), fill=INK)                   # progress
    return im
def title_frame(u):
    im = Image.new("RGB", (1920, 1080), INK); d = ImageDraw.Draw(im); lines = [("Now the full tour.", 120, (255, 255, 255)), ("Slash commands  ·  agents  ·  simulator  ·  lab  ·  review", 36, (150, 150, 158))]
    y = 420
    for i, (txt, sz, col) in enumerate(lines):
        band = Image.new("RGBA", (1920, sz + 40), (0, 0, 0, 0)); bd = ImageDraw.Draw(band); p = eo((u - .15 - i * .35) / .6); tw = bd.textlength(txt, font=font(sz)); bd.text((960 - tw / 2, 10 + (1 - p) * (sz + 30)), txt, font=font(sz), fill=col + (255,)); im.paste(band, (0, y), band); y += sz + 50
    d.ellipse((960 - 12, 250 - 12, 960 + 12, 250 + 12), fill=LIME); return im
def scene_frame(sc, t, ctx):
    name, a, b, kind, src, heads, keys, chap, subs, sfx = sc[:10]; rate = sc[10] if len(sc) > 10 else 1.0; u = max(0, t - a)
    if kind == "film":
        ctx["pg"].evaluate(f"seek({ctx['ST'][src] + min(u, (b - a) - .02)})"); return Image.open(io.BytesIO(ctx["pg"].screenshot(type="png"))).convert("RGB")
    if kind == "title": return title_frame(u)
    clips = ctx["clips"]
    if src not in clips: clips[src] = Clip(src)
    c = clips[src]; layer = window_layer(c.at(c.lead + u * rate), keys, u * rate, (b - a) * rate); return overlay(layer, sc, u, t)
def transition(A, B, kind, e):
    W, Hh = 1920, 1080; out = Image.new("RGB", (W, Hh), BG)
    if kind == "push_left": out.paste(A, (int(-W * e), 0)); out.paste(B, (int(W * (1 - e)), 0))
    elif kind == "push_up": out.paste(A, (0, int(-Hh * e))); out.paste(B, (0, int(Hh * (1 - e))))
    elif kind == "cover_up":
        sh = Image.new("RGBA", (W, 60), (0, 0, 0, 0)); out.paste(A, (0, 0)); y = int(Hh * (1 - e)); g = Image.new("L", (W, 60)); g.putdata([int(46 * (1 - i // W / 60)) for i in range(W * 60)])
        out.paste((0, 0, 0), (0, max(0, y - 60)), g) if y - 60 >= 0 else None; out.paste(B, (0, y))
    else:
        out.paste(A, (0, 0)); x = int(-W * (1 - e)); out.paste(B, (x, 0))
    return out
def render(limit=None):
    ctx = dict(clips={}); n = int((limit or TOTAL) * FPS)
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1920, "height": 1080}); pg.goto("file://" + H + "/film.html"); pg.wait_for_timeout(500)
        pg.evaluate("window.NOFLOOD=true;setDur([7.1,0,0,0,0,0,0,15.76,7.2])"); ctx["pg"] = pg; ctx["ST"] = pg.evaluate("ST")
        out = av.open(H + "/silent_long.mp4", "w"); st = out.add_stream("libx264", rate=FPS); st.width, st.height, st.pix_fmt = 1920, 1080, "yuv420p"; st.options = {"crf": "17", "preset": "medium"}
        for f in range(n):
            t = f / FPS; i = next((k for k, s in enumerate(SC) if s[1] <= t < s[2]), len(SC) - 1); cur = SC[i]; nxt = SC[i + 1] if i + 1 < len(SC) else None; prv = SC[i - 1] if i else None
            TW = .38; im = None
            if nxt and t > cur[2] - TW: e = eio((t - (cur[2] - TW)) / (2 * TW)); im = transition(scene_frame(cur, t, ctx), scene_frame(nxt, t, ctx), TRANS[i % 4], e)
            elif prv and t < cur[1] + TW: e = eio((t - (cur[1] - TW)) / (2 * TW)); im = transition(scene_frame(prv, t, ctx), scene_frame(cur, t, ctx), TRANS[(i - 1) % 4], e)
            else: im = scene_frame(cur, t, ctx)
            for pk in st.encode(av.VideoFrame.from_image(im)): out.mux(pk)
            if f % 150 == 0: print("frame", f, "/", n, flush=True)
        for pk in st.encode(): out.mux(pk)
        out.close(); b.close()
    return n / FPS
def audio(dur):
    nn = int(dur * SR); y = np.zeros(nn); rs = np.random.RandomState(3)
    def add(at, s, g=1.0):
        i = int(at * SR)
        if 0 <= i < nn: e = min(nn, i + len(s)); y[i:e] += s[: e - i] * g
    def mix(a, b2): m = np.zeros(max(len(a), len(b2))); m[:len(a)] += a; m[:len(b2)] += b2; return m
    def tone(fq, d, dec=8, sh=0): x = np.arange(int(d * SR)) / SR; return np.sin(2 * np.pi * fq * x + sh) * np.exp(-dec * x)
    def noise(d, dec=6, lp=.2): x = rs.randn(int(d * SR)); k = max(1, int(1 / lp)); x = np.convolve(x, np.ones(k) / k, "same"); return x * np.exp(-dec * np.arange(len(x)) / SR)
    click = lambda: mix(tone(1800, .03, 120), noise(.02, 200, .5) * .5); pop = lambda: mix(tone(620, .12, 30), tone(1240, .08, 40) * .4)
    chime = lambda: mix(mix(tone(880, .6, 6), tone(1320, .6, 7) * .6), tone(1760, .5, 8) * .3)
    swoosh = lambda d=.6: noise(d, 2.2, .04) * np.sin(np.linspace(0, np.pi, int(d * SR))) ** 1.5 * 1.3
    thump = lambda: mix(tone(55, .35, 9) * 1.4, tone(110, .15, 25))
    for k, s in enumerate(SC[1:]): add(s[1] - .38, swoosh(), .3); add(s[1] - .05, thump(), .5)
    def typing(t0, n, gap=.062): [add(t0 + i * gap, click(), .2) for i in range(n)]
    typing(7.9, 36); add(13.3, pop(), .45)
    for t0 in (38.6, 40.3, 41.9, 43.6, 44.3, 45.3, 47.1, 49): add(t0, pop(), .35)
    typing(54.2, 10); add(57.1, chime(), .3); add(62, click(), .35); add(62.7, chime(), .3); typing(73.5, 18, .07); add(75.4, pop(), .35)
    st = {x[0]: x[1] for x in SC}
    add(st["cmds"] + 1.3, click(), .3); typing(st["cmds"] + 2.6, 8, .13); typing(st["cmds"] + 8.6, 4, .13)
    typing(st["agentrun"] + .6, 52, .05); add(st["agentrun"] + 3.3, pop(), .45)
    for k in range(9): add(st["agentrun"] + 4.2 + k * .9, pop(), .22)
    add(st["agentrun"] + 15, chime(), .35)
    typing(st["simtabs"] + 3, 44, .08); [add(st["simtabs"] + t0, click(), .35) for t0 in (2, 6, 7.8, 10.5, 12.2, 14.2)]; add(st["simtabs"] + 16.5, chime(), .3)
    [add(st["labhw"] + t0, click(), .35) for t0 in (1.9, 3.7, 5.2, 10.4)]; add(st["labhw"] + 8, chime(), .3)
    [add(st["libacct"] + t0, click(), .35) for t0 in (.4, 2.9, 5.2)]; add(st["tour"] + 2, click(), .3)
    [add(st["revauto"] + t0, click(), .3) for t0 in (.4, 3)]; add(st["revauto"] + 16, chime(), .35)
    typing(st["libacct"] + .4, 3, .12); add(st["libacct"] + 2.5, click(), .3); typing(st["libacct"] + 3.2, 18, .07); add(st["libacct"] + 5.2, pop(), .35); add(st["end"] + .7, chime(), .45)
    # music bed: 120 BPM, kick + hats + chord plucks (Am F C G), quieter under the voice-over
    prog = [(220, 261.6, 329.6), (174.6, 220, 261.6), (261.6, 329.6, 392), (196, 246.9, 293.7)]
    for bar in range(int(dur / 2) + 1):
        ch = prog[bar % 4]
        for q in range(4):
            tt = bar * 2 + q * .5
            if q % 2 == 0: add(tt, tone(62, .16, 28) * 1.0, .16)
            add(tt + .25, noise(.04, 90, .35), .035)
            add(tt, tone(ch[q % 3] * 2, .5, 5), .03); add(tt + .25, tone(ch[(q + 1) % 3] * 2, .35, 7), .02)
        add(bar * 2, tone(ch[0] / 2, 1.9, 1.2), .035)
    def readv(fp):
        c = av.open(fp); v = np.concatenate([fr.to_ndarray().reshape(-1) for fr in c.decode(audio=0)]).astype(float)
        if abs(v).max() > 2: v /= 32768
        return v / abs(v).max() * .9
    v1 = readv(VOICE); duck = np.ones(nn); duck[: len(v1) + SR] = .55
    if os.path.exists(VOICE2): duck[int(96.5 * SR): int(96.5 * SR) + int(110 * SR)] = .55
    y = y * duck; y[: len(v1)] += v1[: nn]
    if os.path.exists(VOICE2): v2 = readv(VOICE2); i = int(96.5 * SR); y[i:i + len(v2)] += v2[: nn - i]; duck[i:i + len(v2) + SR] = .55; y[i:] *= 1.0
    y = np.tanh(y * 1.15) * .92; w = wave.open(H + "/audio_long.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype("<i2").tobytes()); w.close()
def mux(name):
    v = av.open(H + "/silent_long.mp4"); a = av.open(H + "/audio_long.wav"); o = av.open(H + "/" + name, "w")
    vs = o.add_stream_from_template(v.streams.video[0]); as_ = o.add_stream("aac", rate=SR); as_.layout = "mono"
    for pk in v.demux(v.streams.video[0]):
        if pk.dts is None: continue
        pk.stream = vs; o.mux(pk)
    for fr in a.decode(a.streams.audio[0]):
        for pk in as_.encode(fr): o.mux(pk)
    for pk in as_.encode(): o.mux(pk)
    o.close()
if __name__ == "__main__":
    lim = float(sys.argv[1]) if len(sys.argv) > 1 else None; d = render(lim); audio(d); mux("qubit_research_long.mp4" if not lim else "preview_long.mp4"); print("done", d)
