# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools", "uharfbuzz", "pillow"]
# ///
"""Builds every image in the profile README.

    uv run assets/src/build.py            everything
    uv run assets/src/build.py metrics    only the stats, with fresh numbers from `gh`

Text is drawn as outlines because GitHub does not load web fonts inside README images.
"""
import collections, datetime, functools, json, pathlib, subprocess, sys, tempfile
import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

SRC = pathlib.Path(__file__).resolve().parent
OUT, ROOT = SRC.parent, SRC.parent.parent
ORANGE, INK, TILE, LINE = "#f97316", "#030712", "#111827", "#374151"
WHITE, SOFT, DEEP = "#f9fafb", "#9ca3af", "#c2410c"
FONTS = {"r": "MonaText-Regular", "s": "MonaText-Semi", "b": "MonaText-Bold", "h": "MonaWide-Heavy"}


@functools.cache
def font(k):
    p = SRC / "fonts" / f"{FONTS[k]}.ttf"
    tt = TTFont(p)
    return tt, tt.getGlyphSet(), hb.Font(hb.Face(hb.Blob.from_file_path(str(p))))


def shape(s, k, size, track):
    tt, gs, f = font(k)
    buf = hb.Buffer(); buf.add_str(s); buf.guess_segment_properties()
    hb.shape(f, buf, {"kern": True, "liga": False})
    z, x, out = size / tt["head"].unitsPerEm, 0, []
    for i, p in zip(buf.glyph_infos, buf.glyph_positions):
        out.append((tt.getGlyphName(i.codepoint), x + p.x_offset * z))
        x += p.x_advance * z + track * size
    return out, x - track * size, z, gs


def width(s, k, size, track=0):
    return shape(s, k, size, track)[1]


def text(x, y, s, k, size, fill, anchor="start", track=0):
    glyphs, w, z, gs = shape(s, k, size, track)
    x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
    pen = SVGPathPen(gs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    for name, gx in glyphs:
        gs[name].draw(TransformPen(pen, (z, 0, 0, -z, x + gx, y)))
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
            f'<title>{title}</title>{body}</svg>\n')


def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}"{extra}/>'


# ---------------------------------------------------------------- header
# The name is a label selected on the Visual Basic 6 form designer: dotted grid,
# eight handles, and a resize that snaps to the grid.
def header(name, W, H, box, lines, size, tag, tagsize, tagy):
    G = 12
    x0, y0, x1, y1 = (v * G for v in box)
    start = 5 * G
    run = x1 - x0 - start
    steps = run // (3 * G)
    b = f'<defs><pattern id="g" width="{G}" height="{G}" patternUnits="userSpaceOnUse">' \
        f'<rect x="{G/2-.8:g}" y="{G/2-.8:g}" width="1.6" height="1.6" fill="{DEEP}" opacity=".62"/></pattern>' \
        f'<clipPath id="c"><rect class="c" x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}"/></clipPath></defs>'
    b += f'''<style>
.c{{transform-origin:{x0}px 0}}
.o{{opacity:0}}
@media (prefers-reduced-motion:no-preference){{
.c{{animation:c 1.15s .45s steps({steps}) backwards}}
.e{{animation:e 1.15s .45s steps({steps}) backwards}}
.m{{animation:m 1.15s .45s steps({steps}) backwards}}
.o{{animation:o 1.6s linear}}
}}
@keyframes c{{from{{transform:scaleX({start/(x1-x0):.5f})}}}}
@keyframes e{{from{{transform:translateX({-run}px)}}}}
@keyframes m{{from{{transform:translateX({-run/2:g}px)}}}}
@keyframes o{{0%,99%{{opacity:.55}}100%{{opacity:0}}}}
</style>'''
    b += rect(0, 0, W, H, ORANGE) + rect(0, 0, W, H, "url(#g)")
    b += f'<g class="o"><rect class="c" x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}" fill="none" stroke="{INK}" vector-effect="non-scaling-stroke"/></g>'
    b += '<g clip-path="url(#c)">' + "".join(
        text(x0 + 14, y, s, "h", size, INK, track=-.04) for s, y in lines) + "</g>"
    hs = lambda x, y: rect(x - 5, y - 5, 10, 10, INK)
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    b += hs(x0, y0) + hs(x0, ym) + hs(x0, y1)
    b += f'<g class="m">{hs(xm, y0)}{hs(xm, y1)}</g><g class="e">{hs(x1, y0)}{hs(x1, ym)}{hs(x1, y1)}</g>'
    for i, t in enumerate(tag):
        b += text(x0, tagy + i * tagsize * 1.32, t, "s", tagsize, INK, track=-.012)
    (OUT / name).write_text(svg(W, H, b, "Utku Halis. " + " ".join(tag)))


def headers():
    header("header.svg", 852, 288, (3, 3, 68, 15), [("Utku Halis", 161)], 146,
           ["Web, mobile and ERP by day. Kernels and consoles by night."], 24, 233)
    header("header-mobile.svg", 396, 372, (2, 2, 31, 21), [("Utku", 124), ("Halis", 224)], 112,
           ["Web, mobile and ERP by day.", "Kernels and consoles by night."], 21, 300)


# ---------------------------------------------------------------- links
def links():
    for name, label, main in [("mail", "hi@kodla.agency", 1), ("kodla", "kodla.agency", 0),
                              ("site", "utkuhalis.com.tr", 0), ("linkedin", "LinkedIn", 0)]:
        w = round(width(label, "b", 16)) + 36
        b = rect(0, 0, w, 42, ORANGE if main else INK) + text(18, 26.5, label, "b", 16, INK if main else WHITE)
        (OUT / f"link-{name}.svg").write_text(svg(w, 42, b, label))


# ---------------------------------------------------------------- toolbox
TOOLS = [(None, "arrow"), ("PHP", "php"), ("Laravel", "laravel"), ("CodeIgniter", "codeigniter"),
         ("WordPress", "wordpress"), ("WooCommerce", "woocommerce"), ("Node.js", "nodedotjs"), ("JavaScript", "javascript"),
         ("TypeScript", "typescript"), ("MySQL", "mysql"), ("PostgreSQL", "postgresql"), ("Redis", "redis"),
         ("Nginx", "nginx"), ("Docker", "docker"), ("Kubernetes", "kubernetes"), ("GitHub Actions", "githubactions"),
         ("Linux", "linux"), ("Git", "git"), ("Flutter", "flutter"), ("Dart", "dart"),
         ("React Native", "react"), ("Python", "python"), ("Odoo", "odoo"), ("Fastlane", "fastlane"),
         ("Visual Basic", "=VB"), ("C", "c"), ("C++", "cplusplus"), ("C#", "=C#"),
         (".NET", "dotnet"), ("Raspberry Pi", "raspberrypi"), ("Godot", "godotengine"), ("Unreal Engine", "unrealengine")]


# wordmark logos need more room than the square ones to look the same size
OPTICAL = {"woocommerce": 1.75, "odoo": 1.55, "mysql": 1.35, "dotnet": 1.35}


def toolbox(name, cols, cw, ch, size, wide=0):
    icons, gap, b = json.loads((SRC / "icons.json").read_text()), 2, ""
    rows = (len(TOOLS) + wide) // cols
    W, H = cols * cw + (cols - 1) * gap, rows * ch + (rows - 1) * gap
    for i, (label, ic) in enumerate(TOOLS):
        sel = ic == "arrow"
        n = i if sel else i + wide
        w = cw + wide * (cw + gap) if sel else cw
        x, y = (n % cols) * (cw + gap), (n // cols) * (ch + gap)
        b += rect(x, y, w, ch, ORANGE if sel else INK)
        cx, s = x + w / 2, 32 * OPTICAL.get(ic, 1)
        iy = y + (ch - s) / 2 if sel else y + ch / 2 - 15 - s / 2
        if sel:
            b += f'<path transform="translate({cx-11:g} {iy:g}) scale(1.6)" fill="{INK}" d="M1 0v17l4-3.8 2.7 6.3 2.9-1.2-2.7-6.2H14z"/>'
        elif ic[0] == "=":
            b += text(cx, iy + 27, ic[1:], "h", 29, ORANGE, "middle", -.04)
        else:
            b += f'<path transform="translate({cx-s/2:g} {iy:g}) scale({s/24:.4f})" fill="{ORANGE}" d="{icons[ic]}"/>'
        if label:
            assert width(label, "s", size) < cw - 4, label
            b += text(cx, y + ch / 2 + 25, label, "s", size, WHITE, "middle")
    (OUT / name).write_text(svg(W, H, b, "Toolbox: " + ", ".join(l for l, _ in TOOLS if l)))


# ---------------------------------------------------------------- stats
OWNERS = ["utkuhalis", "AnyTogether", "AnyDevStudio"]
Q_REPOS = ("query($q:String!,$endCursor:String){repositoryOwner(login:$q){repositories(first:100,after:$endCursor,"
           "ownerAffiliations:OWNER){pageInfo{hasNextPage endCursor} nodes{isPrivate isFork stargazerCount "
           "languages(first:100){edges{size node{name}}}}}}}")
Q_ME = ("query{viewer{contributionsCollection{totalCommitContributions totalPullRequestContributions "
        "contributionCalendar{totalContributions weeks{firstDay contributionDays{contributionCount}}}}}}")


def fetch():
    me = json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", "query=" + Q_ME]))["data"]["viewer"]["contributionsCollection"]
    procs = [subprocess.Popen(["gh", "api", "graphql", "--paginate", "-f", "query=" + Q_REPOS, "-f", "q=" + o, "--jq",
                               ".data.repositoryOwner.repositories.nodes[]|@json"], stdout=subprocess.PIPE, text=True) for o in OWNERS]
    repos = []
    for p in procs:
        out, _ = p.communicate()
        if p.returncode:
            sys.exit("gh failed while listing repositories")
        repos += map(json.loads, out.splitlines())
    langs = collections.Counter()
    for r in repos:
        if not r["isFork"]:
            for e in r["languages"]["edges"]:
                if e["node"]["name"] not in {"HTML", "CSS", "SCSS"}:
                    langs[e["node"]["name"]] += e["size"]
    total = sum(langs.values())
    return dict(contributions=me["contributionCalendar"]["totalContributions"], commits=me["totalCommitContributions"],
                prs=me["totalPullRequestContributions"], repos=len(repos), private=sum(r["isPrivate"] for r in repos),
                stars=sum(r["stargazerCount"] for r in repos),
                langs=[(n, z / total * 100) for n, z in langs.most_common(8)],
                weeks=[(w["firstDay"], sum(d["contributionCount"] for d in w["contributionDays"]))
                       for w in me["contributionCalendar"]["weeks"]],
                date=datetime.date.today().isoformat())


def stats(path, d, W, mobile):
    P = 20 if mobile else 32
    I, b = W - 2 * P, ""
    big = 84 if mobile else 96
    b += text(P - 4, P + big * .74, f'{d["contributions"]:,}', "b", big, WHITE, track=-.045)
    b += text(P, P + big * .74 + 32, "contributions in the last year", "r", 17, SOFT)
    facts = [(f'{d["commits"]:,}', "commits"), (f'{d["prs"]:,}', "pull requests"),
             (f'{d["repos"]:,}', f'repositories, {d["private"]:,} private'), (f'{d["stars"]:,}', "stars earned")]
    fy = P + big * .74 + 84 if mobile else P + 20
    fx, cw = (P, I / 2) if mobile else (W - P - 372, 176)
    for i, (n, l) in enumerate(facts):
        x, y = fx + (i % 2) * cw, fy + (i // 2) * 62
        if mobile and i == 2: l = "repositories"
        b += text(x, y, n, "b", 25, WHITE, track=-.02) + text(x, y + 21, l, "r", 14.5, SOFT)
    # weekly columns
    top, ph = (fy + 136, 130) if mobile else (200, 136)
    base, weeks = top + ph, d["weeks"]
    peak = max(v for _, v in weeks)
    step = 200 if peak <= 600 else 400 if peak <= 1400 else 1000
    y = lambda v: base - v / (peak * 1.06) * ph
    axis = 32
    for t in range(0, peak + 1, step):
        b += rect(P + axis, round(y(t)), I - axis, 1, LINE if t == 0 else TILE)
        b += text(P + axis - 8, y(t) + 4.5, f"{t:,}", "r", 12.5, SOFT, "end")
    slot = (I - axis) / len(weeks)
    bw, last = slot - (1.6 if mobile else 3), None
    for i, (day, v) in enumerate(weeks):
        x, dt = P + axis + i * slot, datetime.date.fromisoformat(day)
        if v:
            h, r = max(base - y(v), 1.5), 0
            r = min(2.5, h, bw / 2)
            b += (f'<path fill="{ORANGE}" d="M{x:.2f} {base}v{-(h-r):.2f}q0 {-r:.2f} {r:.2f} {-r:.2f}h{bw-2*r:.2f}'
                  f'q{r:.2f} 0 {r:.2f} {r:.2f}v{h-r:.2f}z"/>')
        if v == peak:
            b += text(x + bw, y(v) - 9, f"{v:,} in one week", "s", 13.5, WHITE, "end")
        if dt.month != last:
            if last is not None and (not mobile or dt.month % 3 == 1) and i < len(weeks) - 2:
                b += text(x, base + 20, dt.strftime("%b"), "r", 12.5, SOFT)
            last = dt.month
    # languages
    ly = base + 62
    b += text(P, ly, "Most used languages", "b", 17, WHITE)
    cols = 1 if mobile else 2
    colw = (I - 40 * (cols - 1)) / cols
    rows = -(-len(d["langs"]) // cols)
    lab, val = 88, 50
    for i, (n, pc) in enumerate(d["langs"]):
        x, yy = P + (i // rows) * (colw + 40), ly + 32 + (i % rows) * 27
        full = colw - lab - val
        b += text(x, yy, n, "s", 14.5, WHITE)
        b += rect(x + lab, yy - 10, max(full * pc / d["langs"][0][1], 2), 10, ORANGE, ' rx="2"')
        b += text(x + colw, yy, f"{pc:.1f}%", "r", 14.5, SOFT, "end")
    end = ly + 32 + rows * 27
    note = [f'Updated {d["date"]}.', "Languages leave out forks, HTML and CSS."]
    for t in note if mobile else [" ".join(note)]:
        b += text(P, end + 12, t, "r", 12.5, SOFT)
        end += 18
    end -= 18
    H = round(end + 12 + P - 4)
    title = (f'{d["contributions"]:,} contributions, {d["commits"]:,} commits and {d["prs"]:,} pull requests in the last year. '
             f'{d["repos"]:,} repositories, {d["stars"]:,} stars. Languages: ' + ", ".join(f"{n} {p:.1f}%" for n, p in d["langs"]))
    path.write_text(svg(W, H, rect(0, 0, W, H, INK) + b, title))


def metrics():
    d = fetch()
    stats(ROOT / "metrics.svg", d, 852, False)
    stats(OUT / "metrics-mobile.svg", d, 328, True)
    print({k: v for k, v in d.items() if k != "weeks"})


# ---------------------------------------------------------------- project cards
def cards():
    from PIL import Image
    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    jobs = {"card-anytogether": ("#a", 852, 400), "card-anytogether-mobile": ("#am", 396, 480), "card-studio": ("#s", 418, 330),
            "card-ps3": ("#p", 418, 330), "card-arm-os": ("#o", 418, 330), "card-rs7": ("#r", 418, 330)}
    with tempfile.TemporaryDirectory() as t:
        procs = {n: subprocess.Popen([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                                      f"--user-data-dir={t}/{n}", f"--window-size={w},{max(h, 500)}", f"--screenshot={t}/{n}.png",
                                      (SRC / "cards.html").as_uri() + sel], stderr=subprocess.DEVNULL) for n, (sel, w, h) in jobs.items()}
        for n, p in procs.items():
            p.wait(60)
            _, w, h = jobs[n]
            Image.open(f"{t}/{n}.png").convert("RGB").crop((0, 0, w * 2, h * 2)).save(OUT / f"{n}.webp", quality=86, method=6)


if __name__ == "__main__":
    if sys.argv[1:] == ["metrics"]:
        metrics()
    else:
        headers(); links(); toolbox("toolbox.svg", 8, 104.75, 96, 12.6); toolbox("toolbox-mobile.svg", 3, 105, 84, 13, wide=1); cards(); metrics()
