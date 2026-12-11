"""Builds the GitHub profile README panels from betox.me's own design system.
Fonts are the site's own (Archivo, Fraunces, Inter, JetBrains Mono), instanced,
subset per panel and embedded as WOFF2 so they render on GitHub exactly."""
import sys, os, io, base64, html
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "shim"))
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools import subset
from PIL import Image
from shape import Face

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out", "assets"); os.makedirs(OUT, exist_ok=True)
F = lambda n: os.path.join(ROOT, "fonts", n)

# ── font instances (family id → file, axes) ───────────────────────────────
FONTS = {
  "ARCH": ("archivo.ttf", dict(wght=800)),
  "FR440": ("fraunces.ttf", dict(opsz=144, wght=440, SOFT=0)),
  "FR540": ("fraunces.ttf", dict(opsz=144, wght=540, SOFT=0)),
  "FR380": ("fraunces.ttf", dict(opsz=144, wght=380, SOFT=0)),
  "FRS": ("fraunces.ttf", dict(opsz=36, wght=440, SOFT=0)),
  "FRI": ("fraunces-italic.ttf", dict(opsz=144, wght=380, SOFT=0)),
  "INT": ("inter.ttf", dict(wght=400)),
  "INTM": ("inter.ttf", dict(wght=500)),
  "MONO": ("jetbrains.ttf", dict(wght=500)),
}
_faces, _inst = {}, {}
def face(k):
    if k not in _faces:
        f, ax = FONTS[k]; _faces[k] = Face(F(f), **ax)
    return _faces[k]
def instance(k):
    if k not in _inst:
        f, ax = FONTS[k]
        t = TTFont(F(f)); t = instancer.instantiateVariableFont(t, ax)
        b = io.BytesIO(); t.save(b); _inst[k] = b.getvalue()
    return _inst[k]
def woff2(k, chars):
    t = TTFont(io.BytesIO(instance(k)))
    opts = subset.Options(); opts.flavor = "woff2"; opts.layout_features = ["kern"]; opts.name_IDs = []
    opts.notdef_outline = True; opts.hinting = False
    s = subset.Subsetter(opts); s.populate(text="".join(sorted(chars)) + " "); s.subset(t)
    b = io.BytesIO(); t.flavor = "woff2"; t.save(b); return b.getvalue()

# ── tokens (from app/globals.css) ──────────────────────────────────────────
INK = dict(bg="#181410", fg="#f3efe7", muted="#b4a892", faint="#7c715d", line="#f3efe7", lo=.16, accent="#f2622e")
PAPER = dict(bg="#f3efe7", bg2="#ece5d8", surface="#f8f5ee", fg="#17130e", muted="#5c5446", faint="#9a8f7c", line="#17130e", lo=.16, accent="#d8431a")
W, G = 1200, 64

def esc(s): return html.escape(s, quote=False)
def b64png(path_or_img, colors=None, fmt="PNG", q=82):
    im = Image.open(path_or_img) if isinstance(path_or_img, str) else path_or_img
    if colors: im = im.convert("RGB").quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    b = io.BytesIO()
    if fmt == "JPEG": im.convert("RGB").save(b, "JPEG", quality=q, optimize=True, progressive=True)
    else: im.save(b, "PNG", optimize=True)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(b.getvalue()).decode()

class Doc:
    def __init__(s, h, label):
        s.h, s.alt, s.els, s.defs, s.used, s.css = h, label, [], [], {}, []
    def add(s, x): s.els.append(x)
    def _use(s, k, txt): s.used.setdefault(k, set()).update(txt)
    def text(s, k, x, y, size, txt, fill, anchor="start", ls=0, op=None, cls=None, upper=False, extra=""):
        if upper: txt = txt.upper()
        s._use(k, txt)
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        l = f' letter-spacing="{ls*size:.2f}"' if ls else ""
        o = f' fill-opacity="{op}"' if op is not None else ""
        c = f' class="{cls}"' if cls else ""
        s.add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{k}" font-size="{size}" fill="{fill}"{a}{l}{o}{c} {extra}>{esc(txt)}</text>')
    def runs(s, x, y, size, parts, anchor="start", ls=0, cls=None):
        """parts: [(fontkey, text, fill)] on one line."""
        sp = []
        for k, t, fill in parts:
            s._use(k, t); sp.append(f'<tspan font-family="{k}" fill="{fill}">{esc(t)}</tspan>')
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        l = f' letter-spacing="{ls*size:.2f}"' if ls else ""
        c = f' class="{cls}"' if cls else ""
        s.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}"{a}{l}{c} xml:space="preserve">{"".join(sp)}</text>')
    def para(s, k, x, y, size, txt, fill, maxw, lh=1.5, ls=0, cls=None):
        lines = face(k).wrap(txt, size, maxw, ls * 1000)
        for i, l in enumerate(lines): s.text(k, x, y + i * size * lh, size, l, fill, ls=ls, cls=cls)
        return y + (len(lines) - 1) * size * lh
    def label(s, x, y, txt, fill, anchor="start", size=15, ls=.16, cls=None):
        s.text("MONO", x, y, size, txt, fill, anchor, ls=ls, upper=True, cls=cls)
    def eyebrow(s, x, y, txt, t, size=15):
        s.text("MONO", x, y, size * .75, "✦", t["accent"])
        s.label(x + size * 1.25, y, txt, t["muted"], size=size, ls=.18)
    def rule(s, x1, x2, y, t, op=None):
        s.add(f'<rect x="{x1}" y="{y:.1f}" width="{x2-x1}" height="1" fill="{t["line"]}" fill-opacity="{op if op is not None else t["lo"]}"/>')
    def save(s, name):
        fonts = []
        for k, chars in s.used.items():
            fonts.append(f'@font-face{{font-family:"{k}";src:url(data:font/woff2;base64,{base64.b64encode(woff2(k, chars)).decode()}) format("woff2");}}')
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{s.h:.0f}" viewBox="0 0 {W} {s.h:.0f}" role="img" aria-label="{html.escape(s.alt)}">'
               f'<defs><clipPath id="frame"><rect width="{W}" height="{s.h:.0f}" rx="12"/></clipPath>{"".join(s.defs)}</defs>'
               f'<style>{"".join(fonts)}{"".join(s.css)}</style><g clip-path="url(#frame)">{"".join(s.els)}</g></svg>')
        open(os.path.join(OUT, name), "w").write(svg)
        print(f"{name:14s} {len(svg)//1024:5d} KB  h={s.h:.0f}")

EASE = "cubic-bezier(.16,1,.3,1)"
PING = """.ping{transform-box:fill-box;transform-origin:center;animation:ping 1.6s cubic-bezier(0,0,.2,1) infinite}
@keyframes ping{75%,100%{transform:scale(2.6);opacity:0}}"""
REDUCE = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"

def shader_bg(d, img, t, overlay):
    d.add(f'<rect width="{W}" height="{d.h}" fill="{t["bg"]}"/>')
    d.add(f'<image href="{b64png(img, colors=48)}" width="{W}" height="{d.h}" preserveAspectRatio="xMidYMid slice" style="image-rendering:pixelated"/>')
    gid = "ov" + str(len(d.defs))
    stops = "".join(f'<stop offset="{o}" stop-color="{t["bg"]}" stop-opacity="{a}"/>' for o, a in overlay)
    d.defs.append(f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">{stops}</linearGradient>')
    d.add(f'<rect width="{W}" height="{d.h}" fill="url(#{gid})"/>')

def dot(d, x, y, color, ping=False):
    if ping: d.add(f'<circle cx="{x}" cy="{y}" r="4" fill="{color}" class="ping" opacity=".7"/>')
    d.add(f'<circle cx="{x}" cy="{y}" r="4" fill="{color}"/>')

def pill(d, x, y, txt, t, primary=True, size=17):
    w = face("INTM").width(txt, size) + 56; h = 52
    if primary: d.add(f'<rect x="{x}" y="{y}" width="{w:.0f}" height="{h}" rx="26" fill="{t["accent"]}"/>')
    else: d.add(f'<rect x="{x+.5}" y="{y+.5}" width="{w-1:.0f}" height="{h-1}" rx="26" fill="none" stroke="{t["fg"]}" stroke-opacity=".34"/>')
    d.text("INTM", x + w / 2, y + 33, size, txt, "#f8f5ee" if primary else t["fg"], "middle")
    return w

# ═══════════════════════════════════════════════════════════════ HERO
def hero():
    t = INK; H = 905
    d = Doc(H, "Design. Build. Ship. Othmane Bouchta, a UI/UX designer and full-stack engineer in Khouribga, Morocco, who takes products from the first Figma frame to a deployed, scalable app.")
    shader_bg(d, os.path.join(ROOT, "img", "shader-hero.png"), t, [(0, .4), (.5, .1), (1, 1)])
    d.css += [PING, REDUCE,
      f".rise{{animation:rise 1s {EASE} both}}@keyframes rise{{from{{transform:translateY(110%)}}to{{transform:none}}}}",
      ".top{animation:fade .8s ease .2s both}@keyframes fade{from{opacity:0}to{opacity:1}}",
      f".bot{{animation:up .8s {EASE} .9s both}}@keyframes up{{from{{opacity:0;transform:translateY(20px)}}to{{opacity:1;transform:none}}}}"]
    # top spec row
    cw = (W - 2 * G) / 4
    d.add('<g class="top">')
    dot(d, G + 4, 39, t["accent"])
    d.label(G + 18, 44, "Available — 2026", t["fg"])
    d.label(G + cw, 44, "Khouribga, Morocco", t["muted"])
    d.label(G + 2 * cw, 44, "UI/UX · Full-stack", t["muted"])
    d.label(W - G, 44, "N°001 / Portfolio", t["muted"], "end")
    d.rule(0, W, 76, t)
    d.add(f'<text transform="translate({W-26} {H/2-60}) rotate(90)" font-family="MONO" font-size="13" fill="{t["muted"]}" letter-spacing="4.5" text-anchor="middle">DESIGNER-ENGINEER · MA</text>')
    d._use("MONO", "DESIGNER-ENGINEER · MA")
    d.add('</g>')
    # kinetic headline — same lines, indents and timing as components/home/Hero.tsx
    A = face("ARCH"); size = 252; lh = size * .82; ls = -.035
    cap = A.cap / A.upm * size
    lines = [("DESIGN", 0, False), ("BUILD", .10, False), ("SHIP", .03, True)]
    top = 104
    for i, (word, ind, acc) in enumerate(lines):
        base = top + cap + i * lh
        d.defs.append(f'<clipPath id="l{i}"><rect x="0" y="{base-cap-14:.0f}" width="{W}" height="{cap+30:.0f}"/></clipPath>')
        x = G + ind * (W - 2 * G)
        parts = [("ARCH", word, t["accent"] if acc else t["fg"])] + ([("ARCH", ".", t["accent"])] if acc else [])
        d.add(f'<g clip-path="url(#l{i})"><g class="rise" style="animation-delay:{.35+i*.12:.2f}s">')
        d.runs(x, base, size, parts, ls=ls)
        d.add('</g></g>')
    # bottom row
    by = H - 178
    d.add('<g class="bot">')
    d.rule(0, W, by, t)
    lead = "Othmane Bouchta — a UI/UX designer and full-stack engineer who takes products from the first Figma frame to a deployed, scalable app."
    lines_ = face("INT").wrap(lead, 23, 500)
    for i, l in enumerate(lines_):
        y = by + 58 + i * 33
        if i == 0 and l.startswith("Othmane Bouchta"):
            d.runs(G, y, 23, [("INT", "Othmane Bouchta", t["fg"]), ("INT", l[len("Othmane Bouchta"):], t["muted"])])
        else: d.text("INT", G, y, 23, l, t["muted"])
    bx = G + (W - 2 * G) * 7 / 12 - 10
    w1 = pill(d, bx, by + 50, "Start a project", t)
    pill(d, bx + w1 + 14, by + 50, "View work", t, primary=False)
    d.add('</g>')
    d.save("hero.svg")

# ═══════════════════════════════════════════════════════════════ STATS
def stats():
    t = INK; H = 300
    d = Doc(H, "5+ years building for the web. 15+ products designed and shipped. 2 engineering schools, ENSA and 1337. 100% designed and built end-to-end.")
    shader_bg(d, os.path.join(ROOT, "img", "shader-stats.png"), t, [(0, .55), (1, .55)])
    data = [("5+", "Years building for the web"), ("15+", "Products designed & shipped"),
            ("2", "Engineering schools — ENSA & 1337"), ("100%", "Designed and built end-to-end")]
    cw = (W - 2 * G) / 4
    for i, (v, l) in enumerate(data):
        x = G + i * cw + (32 if i else 0)
        if i: d.add(f'<rect x="{G+i*cw:.0f}" y="74" width="1" height="152" fill="{t["line"]}" fill-opacity="{t["lo"]}"/>')
        d.text("FR380", x, 168, 104, v, t["fg"], ls=-.02)
        d.para("INT", x, 208, 18, l, t["muted"], 190, lh=1.4)
    d.save("stats.svg")

# ═══════════════════════════════════════════════════════════════ WORK
PROJECTS = [
  ("CraftHouse", "B2B Marketplace", 2026, "Full-stack developer", "#c06a3f", None,
   "A verified B2B marketplace connecting Moroccan artisans and cooperatives with buyers, with managed catalogs, certifications and an RFQ workflow."),
  ("Airvora", "Travel Marketplace", 2026, "Founder & full-stack engineer", "#1f7a5e", None,
   "A two-sided travel marketplace: discovery, booking, Stripe payments and operator tools, in English, French and Arabic with RTL."),
  ("ClinicOS", "Healthcare SaaS", 2026, "Full-stack engineer & architect", "#2f6fb0", None,
   "Multi-tenant clinic management: staff operations, patient portal and super-admin in one tenant-isolated system."),
  ("2BAConcours", "EdTech Platform", 2026, "Designer & full-stack engineer", "#b02d94", "2baconcours.com",
   "Exam prep for Moroccan baccalaureate students: structured resources, interactive QCM quizzes and progress tracking."),
  ("Nevali Cosmetics", "B2B Marketplace", 2026, "Full-stack developer", "#c98b9a", None,
   "A cosmetics marketplace where verified partners manage catalogs and buyers source products through a managed RFQ flow."),
  ("Outreach OS", "Lead-Gen / Sales SaaS", 2026, "Full-stack engineer", "#4f7bff", None,
   "Turns raw local-business lists into a managed sales pipeline: import, score, qualify, contact, follow up, close."),
]
def work():
    t = PAPER
    cardw, cardh, gap = (W - 2 * G - 40) / 2, 340, 40
    H = 120 + 230 + 3 * (cardh + 200) + 150
    d = Doc(H, "Selected work: CraftHouse, Airvora, ClinicOS, 2BAConcours, Nevali Cosmetics, Outreach OS. Also shipped: SmaRestau, IncubationOS, Facture.ma, Origine Maroc, Wenovify, Nevali Services.")
    d.add(f'<rect width="{W}" height="{H}" fill="{t["bg"]}"/>')
    y = 112
    d.eyebrow(G, y, "Selected work", t)
    d.text("FR440", G, y + 92, 80, "Case studies,", t["fg"], ls=-.025)
    d.runs(G, y + 92 + 77, 80, [("FRI", "in production", t["accent"]), ("FR440", ".", t["fg"])], ls=-.025)
    d.para("INT", W - G - 400, y + 118, 20, "Products I designed and shipped end to end. Most are private client builds, so each cover stands in for a screenshot. Previews on request.", t["muted"], 400)
    y += 236
    for i, (title, cat, yr, role, acc, live, summ) in enumerate(PROJECTS):
        cx = G + (i % 2) * (cardw + gap); cy = y + (i // 2) * (cardh + 200)
        gid = f"cv{i}"
        d.defs.append(f'<radialGradient id="{gid}" cx="0" cy="0" r="1.2" gradientUnits="objectBoundingBox"><stop offset="0" stop-color="{acc}" stop-opacity=".2"/><stop offset=".55" stop-color="{t["surface"]}"/></radialGradient>')
        d.add(f'<rect x="{cx}" y="{cy}" width="{cardw}" height="{cardh}" rx="10" fill="url(#{gid})"/>')
        d.add(f'<rect x="{cx+.5}" y="{cy+.5}" width="{cardw-1}" height="{cardh-1}" rx="10" fill="none" stroke="{t["line"]}" stroke-opacity="{t["lo"]}"/>')
        d.label(cx + 40, cy + 56, cat, acc)
        d.text("FR440", cx + 40, cy + cardh - 92, 58, title, t["fg"], ls=-.008)
        d.label(cx + 40, cy + cardh - 40, f"Live · {live}" if live else "Private client build · preview on request", t["faint"], size=12, ls=.18)
        my = cy + cardh + 42
        d.text("INTM", cx, my, 18, role, t["fg"])
        d.label(cx + cardw, my, str(yr), t["faint"], "end", size=14)
        d.para("INT", cx, my + 34, 18, summ, t["muted"], cardw - 20, lh=1.5)
    y += 3 * (cardh + 200) + 10
    d.rule(G, W - G, y, t)
    d.label(G, y + 54, "Also shipped", t["muted"], size=14)
    d.text("FRS", G + 200, y + 58, 28, "SmaRestau, IncubationOS, Facture.ma, Origine Maroc, Wenovify", t["fg"])
    d.save("work.svg")

# ═══════════════════════════════════════════════════════════════ ABOUT
EXP = [("Jul 2025 — Present", "Leet Solutions", "Full-stack developer"),
       ("2021 — 2025", "Nevali Services", "Co-founder · design & full-stack"),
       ("Jan — Mar 2025", "Centoria Services", "UI/UX designer & front-end developer"),
       ("Jun — Nov 2024", "DeepEcho", "UI/UX designer · real-time ultrasound app")]
EDU = [("2023 — Present", "1337 Coding School", "42 Network · system programming"),
       ("2021 — 2025", "ENSA Khouribga", "Software engineering")]
def about():
    t = PAPER; H = 1000
    d = Doc(H, "About Othmane Bouchta: UI/UX designer and full-stack engineer trained at ENSA Khouribga and 1337, co-founder of Nevali Services. Experience at Leet Solutions, Nevali Services, Centoria Services and DeepEcho.")
    d.add(f'<rect width="{W}" height="{H}" fill="{t["bg2"]}"/>')
    # portrait (public/images/home/portrait.jpg), 4:5, square corners like the About page
    pw, ph = 440, 550; px, py = G, 110
    im = Image.open(os.path.join(ROOT, "img", "portrait.jpg")).convert("RGB")
    tw, th = im.size; ch = int(tw * ph / pw); top = max(0, int(th * .12))
    im = im.crop((0, top, tw, min(th, top + ch))).resize((pw * 2, ph * 2), Image.LANCZOS)
    d.add(f'<image href="{b64png(im, fmt="JPEG", q=80)}" x="{px}" y="{py}" width="{pw}" height="{ph}" preserveAspectRatio="xMidYMid slice"/>')
    d.add(f'<rect x="{px+.5}" y="{py+.5}" width="{pw-1}" height="{ph-1}" fill="none" stroke="{t["line"]}" stroke-opacity="{t["lo"]}"/>')
    d.label(px, py + ph + 44, "Othmane Bouchta", t["fg"], size=13)
    d.label(px + pw, py + ph + 44, "Khouribga, MA", t["faint"], "end", size=13)
    x = px + pw + 72; cw = W - G - x
    y = 128
    d.label(x, y, "( About )", t["muted"])
    d.runs(x, y + 74, 58, [("FR440", "From the first Figma frame", t["fg"])], ls=-.025)
    d.runs(x, y + 74 + 58, 58, [("FR440", "to a ", t["fg"]), ("FRI", "deployed app", t["accent"]), ("FR440", ".", t["fg"])], ls=-.025)
    y2 = d.para("INT", x, y + 198, 20, "Trained at ENSA Khouribga and 1337 (42 Network), co-founder of Nevali Services. I design interfaces, then build the product behind them: front end, back end and the data model in between.", t["muted"], cw)
    y = y2 + 66
    d.label(x, y, "Experience", t["muted"], size=13); y += 22
    for per, co, role in EXP:
        d.rule(x, W - G, y, t)
        d.label(x, y + 40, per, t["faint"], size=13)
        d.text("FRS", x + 210, y + 44, 28, co, t["fg"])
        d.text("INT", x + 210, y + 72, 16, role, t["muted"])
        y += 92
    d.rule(x, W - G, y, t)
    ey = py + ph + 110
    d.label(px, ey, "Education", t["muted"], size=13); ey += 22
    for per, sc, prog in EDU:
        d.rule(px, px + pw, ey, t)
        d.label(px, ey + 38, per, t["faint"], size=13)
        d.text("FRS", px, ey + 80, 26, sc, t["fg"])
        d.text("INT", px, ey + 106, 16, prog, t["muted"])
        ey += 128
    y = max(y, ey - 30)
    d.h = H = max(y + 90, py + ph + 110)
    d.els[0] = f'<rect width="{W}" height="{H}" fill="{t["bg2"]}"/>'
    d.save("about.svg")

# ═══════════════════════════════════════════════════════════════ TOOLS
TOOLS = [("Data Studio", "Real SQL on CSV, JSON or Parquet, with DuckDB compiled to WebAssembly."),
  ("Brand-in-a-Box", "One seed colour to a full design system, exported to Tailwind and Figma tokens."),
  ("Localization Lab", "An i18n audit with overflow flags, pseudo-localisation and a live RTL preview."),
  ("Background Remover", "Transparent cutouts from an AI model that runs entirely in your browser."),
  ("Code Snippet Studio", "Code to a shareable 2× image. No upload, no watermark."),
  ("Accessibility Auditor", "axe-core WCAG reports with the elements at fault and how to fix them."),
  ("Pattern Wizard", "Plain English to a regex, cron expression or SQL query, explained."),
  ("Mock Data", "Describe a dataset and get realistic rows as JSON, CSV or SQL."),
  ("JSON → Types", "TypeScript interfaces and Zod schemas inferred from any JSON."),
  ("Regex Lab", "Live matching, capture groups and a token-by-token breakdown."),
  ("Cron Builder", "Cron expressions in plain English, with the next runs listed."),
  ("Image Compressor", "WebP, JPEG and PNG compression without uploading a thing.")]
def tools():
    t = INK
    cols, cw_gap = 3, 40
    cw = (W - 2 * G - (cols - 1) * cw_gap) / cols; rh = 150
    H = 112 + 250 + 4 * rh + 110
    d = Doc(H, "Workspace: twelve free tools by Othmane at betox.me/tools, including Data Studio, Brand-in-a-Box, Localization Lab, Background Remover and an Accessibility Auditor.")
    shader_bg(d, os.path.join(ROOT, "img", "shader-tools.png"), t, [(0, .78), (1, .9)])
    y = 112
    d.eyebrow(G, y, "Workspace", t)
    d.text("FR440", G, y + 92, 80, "Twelve free tools,", t["fg"], ls=-.025)
    d.runs(G, y + 92 + 77, 80, [("FRI", "built for my own work", t["accent"]), ("FR440", ".", t["fg"])], ls=-.025)
    d.para("INT", W - G - 340, y + 140, 20, "Open to everyone at betox.me/tools. No sign-up, and most run entirely in the browser.", t["muted"], 340)
    y += 250
    for i, (n, b) in enumerate(TOOLS):
        x = G + (i % cols) * (cw + cw_gap); yy = y + (i // cols) * rh
        d.rule(x, x + cw, yy, t)
        d.text("FRS", x, yy + 48, 27, n, t["fg"])
        d.para("INT", x, yy + 82, 16, b, t["muted"], cw - 10, lh=1.45)
    d.save("tools.svg")

# ═══════════════════════════════════════════════════════════════ WRITING
POSTS = [("May 20, 2026", "Why I design before I write a line of code", "Most products break at the seam between design and engineering. Here's how owning both ends removes that seam entirely.", "Design · Engineering · Process"),
         ("Apr 12, 2026", "Building a two-sided B2B marketplace, end to end", "OrigineMaroc connects certified Moroccan producers with international buyers. A look at designing trust into a cross-border trade platform.", "Case study · Next.js · Product")]
def writing():
    t = PAPER; H = 760
    d = Doc(H, "Writing: Why I design before I write a line of code. Building a two-sided B2B marketplace, end to end.")
    d.add(f'<rect width="{W}" height="{H}" fill="{t["bg"]}"/>')
    y = 112
    d.eyebrow(G, y, "Writing", t)
    d.runs(G, y + 92, 80, [("FR440", "Notes from ", t["fg"]), ("FRI", "the seam", t["accent"]), ("FR440", ".", t["fg"])], ls=-.025)
    y += 170
    for date, title, ex, tags in POSTS:
        d.rule(G, W - G, y, t)
        d.label(G, y + 54, date, t["faint"], size=13)
        ty = d.para("FRS", 330, y + 60, 38, title, t["fg"], 700, lh=1.12, ls=-.01)
        ey = d.para("INT", 330, ty + 48, 18, ex, t["muted"], 700)
        d.label(330, ey + 44, tags, t["faint"], size=12)
        y = ey + 100
    d.rule(G, W - G, y, t)
    d.h = y + 100; d.els[0] = f'<rect width="{W}" height="{d.h}" fill="{t["bg"]}"/>'
    d.save("writing.svg")

# ═══════════════════════════════════════════════════════════════ FOOTER
def footer():
    t = INK; H = 860
    d = Doc(H, "Available for select freelance projects. Let's make something worth keeping. othmanebouchtaa@gmail.com. Khouribga, Morocco, GMT+1. betox.me")
    shader_bg(d, os.path.join(ROOT, "img", "shader-footer.png"), t, [(0, .5), (1, .85)])
    d.css += [PING, REDUCE]
    y = 128
    dot(d, G + 4, y - 5, t["accent"], ping=True)
    d.label(G + 20, y, "Available for select freelance projects", t["muted"])
    d.text("FR540", G, y + 108, 88, "Let's make something", t["fg"], ls=-.035)
    d.runs(G, y + 108 + 76, 88, [("FR540", "worth ", t["fg"]), ("FRI", "keeping", t["accent"]), ("FR540", ".", t["fg"])], ls=-.035)
    by = y + 240
    w = pill(d, G, by, "Start a project", t)
    ex = G + w + 30
    d.text("INT", ex, by + 33, 19, "othmanebouchtaa@gmail.com", t["fg"])
    ew = face("INT").width("othmanebouchtaa@gmail.com", 19)
    d.add(f'<rect x="{ex}" y="{by+40}" width="{ew:.0f}" height="1" fill="{t["fg"]}" fill-opacity=".4"/>')
    # status card
    sx, sw, sy, sh = W - G - 330, 330, 92, 250
    d.add(f'<rect x="{sx+.5}" y="{sy+.5}" width="{sw-1}" height="{sh-1}" rx="6" fill="#f3efe7" fill-opacity=".03" stroke="{t["line"]}" stroke-opacity="{t["lo"]}"/>')
    dot(d, sx + 30, sy + 40, t["accent"], ping=True)
    d.label(sx + 46, sy + 45, "Available for work", t["muted"], size=13)
    d.text("FRS", sx + 26, sy + 112, 28, "Khouribga, Morocco", t["fg"])
    d.text("MONO", sx + 26, sy + 142, 14, "GMT+1", t["faint"])
    d.para("INT", sx + 26, sy + 190, 15, "Designer-engineer shipping products end-to-end. Usually replies within a day.", t["muted"], sw - 52)
    # oversized wordmark
    d.runs(G - 12, H - 120, 300, [("FR540", "betox", t["fg"]), ("FR540", ".", t["accent"]), ("FR540", "me", t["fg"])], ls=-.04, cls="wm")
    d.css.append(".wm tspan{fill-opacity:.07}.wm tspan:nth-child(2){fill-opacity:.22}")
    d.rule(G, W - G, H - 84, t)
    # logo mark (public/logo.png): white mark on black → alpha
    lg = Image.open(os.path.join(ROOT, "img", "logo.png")).convert("L").resize((96, 88), Image.LANCZOS)
    rgba = Image.new("RGBA", lg.size, (243, 239, 231, 0)); rgba.putalpha(lg)
    d.add(f'<image href="{b64png(rgba)}" x="{G}" y="{H-60}" width="24" height="22" opacity=".7"/>')
    d.text("INT", G + 38, H - 43, 15, "© 2026 Othmane Bouchta · Khouribga, Morocco", t["faint"])
    d.text("INT", W - G, H - 43, 15, "Designed & built end-to-end with Next.js", t["faint"], "end")
    d.save("footer.svg")

if __name__ == "__main__":
    for fn in (hero, stats, work, about, tools, writing, footer): fn()
