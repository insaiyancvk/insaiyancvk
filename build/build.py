"""Draws the profile page as SVG images (img/) and writes README.md.

GitHub strips styling from a README, so every block is an image: light and dark, wide and phone.
Text is drawn as outlines, so no font has to load. The daily workflow runs this; only the chart and
the star count change. Usage: GITHUB_TOKEN=... python build/build.py   (or --data file.json)
"""
import datetime as dt
import html
import json
import os
import pathlib
import sys
import urllib.request

import uharfbuzz as hb

ROOT = pathlib.Path(__file__).resolve().parents[1]
USER = "insaiyancvk"
SITE = "https://insaiyancvk.github.io"
# Full addresses: relative ones inside <source> are not safe on the profile page itself.
IMG = f"https://raw.githubusercontent.com/{USER}/{USER}/master/img"
THEMES = {
    "dark": dict(bg="#0d1117", ink="#f0f6fc", text="#c3cbd4", dim="#9198a1", rule="#3d444d", bar="#e6edf3", hot="#ffb000"),
    "light": dict(bg="#ffffff", ink="#1f2328", text="#454c54", dim="#59636e", rule="#d1d9e0", bar="#1f2328", hot="#b35900"),
}
# The 2026 story: these two numbers stay as they are. The chart below them moves on every day.
HEAD = {"wide": ["56 contributions in January.", "4,273 in December."],
        "phone": ["56 contributions", "in January.", "4,273 in December."]}
INTRO = ("I'm Vamshi, a network engineer at Arista Networks. "
         "In 2026 I started managing AI agents and let them write the code.")
W = {"wide": 852, "phone": 360}

BLOB = hb.Blob.from_file_path(str(ROOT / "build/InstrumentSans.ttf"))
FACE = hb.Face(BLOB)


def font(weight):
    f = hb.Font(FACE)
    f.set_variations({"wght": weight, "wdth": 100})
    return f


FONTS = {w: font(w) for w in (400, 600)}


PEN = hb.DrawFuncs()
PEN.set_move_to_func(lambda x, y, d: d.append(f"M{x:.0f} {y:.0f}"))
PEN.set_line_to_func(lambda x, y, d: d.append(f"L{x:.0f} {y:.0f}"))
PEN.set_quadratic_to_func(lambda a, b, x, y, d: d.append(f"Q{a:.0f} {b:.0f} {x:.0f} {y:.0f}"))
PEN.set_cubic_to_func(lambda a, b, e, g, x, y, d: d.append(f"C{a:.0f} {b:.0f} {e:.0f} {g:.0f} {x:.0f} {y:.0f}"))
PEN.set_close_path_func(lambda d: d.append("Z"))


def outline(f, glyph):
    d = []
    f.draw_glyph(glyph, PEN, d)
    return "".join(d)


def shape(s, size, weight, track=0.0):
    f, buf = FONTS[weight], hb.Buffer()
    buf.add_str(s)
    buf.guess_segment_properties()
    hb.shape(f, buf)
    k, x, out = size / FACE.upem, 0.0, []
    for g, p in zip(buf.glyph_infos, buf.glyph_positions):
        d = outline(f, g.codepoint)
        if d:
            out.append((x + p.x_offset * k, d))
        x += p.x_advance * k + track
    return out, x - track, k


def width(s, size, weight=400, track=0.0):
    return shape(s, size, weight, track)[1]


def text(x, y, s, size, fill, weight=400, track=0.0, anchor="start"):
    glyphs, w, k = shape(s, size, weight, track)
    x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
    return f'<g fill="{fill}">' + "".join(
        f'<path transform="translate({x + gx:.2f} {y:.2f}) scale({k:.5f} {-k:.5f})" d="{d}"/>' for gx, d in glyphs) + "</g>"


def wrap(s, size, room):
    lines = [""]
    for word in s.split():
        t = f"{lines[-1]} {word}".strip()
        if width(t, size) > room and lines[-1]:
            lines.append(word)
        else:
            lines[-1] = t
    return lines


def svg(w, h, bg, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
            f'<title>{html.escape(label)}</title><rect width="{w}" height="{h}" fill="{bg}"/>{body}</svg>\n')


def hero(c, size):
    fs, lh, track, intro, room = (62, 64, -2, 22, 690) if size == "wide" else (38, 41, -1.1, 17, 350)
    y, out = fs, []
    for line in HEAD[size]:
        out.append(text(-2 if size == "wide" else -1, y, line, fs, c["ink"], 600, track))
        y += lh
    y += 2 if size == "wide" else -2
    for line in wrap(INTRO, intro, room):
        out.append(text(0, y, line, intro, c["text"]))
        y += intro * 1.42
    return svg(W[size], round(y + 4), c["bg"], "".join(out), " ".join(HEAD["wide"]) + " " + INTRO)


def chart(c, size, days):
    w, top, h, fs = (852, 34, 300, 18) if size == "wide" else (360, 28, 190, 14)
    n, peak = len(days), max(v for _, v in days) or 1
    step, out, hot = w / n, [], None
    for i, (d, v) in enumerate(days):
        bh = max(1.5, v / peak * h)
        is_peak = v == peak and hot is None
        if is_peak:
            hot = (i * step, d, v)
        out.append(f'<rect x="{i * step:.2f}" y="{top + h - bh:.1f}" width="{step * .74:.2f}" height="{bh:.1f}" '
                   f'fill="{c["hot"] if is_peak else c["bar"]}"/>')
    x, d, v = hot
    when = "Christmas Day" if (d.month, d.day) == (12, 25) else f"{d.day} {d:%B}"
    label = f"{v:,} on {when}"
    lw = width(label, fs, 600)
    out.append(text(min(max(x - lw / 2, 0), w - lw), fs, label, fs, c["hot"], 600))
    small = 15 if size == "wide" else 13
    for i, (d, _) in enumerate(days):
        if d.day == 1 and i * step < w - 28 and (size == "wide" or d.month % 2):
            out.append(text(i * step, top + h + 26, f"{d:%b}", small, c["dim"]))
    return svg(w, top + h + 52, c["bg"], "".join(out), f"Contributions per day, last 12 months. Most: {label}.")


def row(c, size, name, desc, link):
    w, out = W[size], [f'<rect width="{W[size]}" height="1" fill="{c["rule"]}"/>']
    if size == "wide":
        fs, h, y = 22, 64, 39
        out.append(text(224, y, desc, 19, c["text"]))
    else:
        fs, y = 20, 33
        lines = wrap(desc, 16, w)
        if len(lines) > 1 and width(lines[-1], 16) < w * .4:   # no lonely last word
            lines = wrap(desc, 16, w * .74)
        for i, line in enumerate(lines):
            out.append(text(0, 59 + i * 22, line, 16, c["text"]))
        h = 59 + len(lines) * 22 - 4
    out.append(text(0, y, name, fs, c["ink"], 600))
    if link:
        out.append(f'<rect y="{y + 5}" width="{width(name, fs, 600):.1f}" height="1.6" fill="{c["ink"]}"/>')
    return svg(w, h, c["bg"], "".join(out), f"{name}: {desc}")


def link(c, size, name):
    w = width(name, 19, 600)
    return svg(round(w + 28), 44, c["bg"], text(0, 27, name, 19, c["ink"], 600) +
               f'<rect y="32" width="{w:.1f}" height="1.6" fill="{c["ink"]}"/>', name)


QUERY = """{ user(login: "%s") { contributionsCollection { contributionCalendar { weeks { contributionDays {
date contributionCount } } } } } repository(owner: "%s", name: "pymusicdl") { stargazerCount } }""" % (USER, USER)


def fetch():
    if "--data" in sys.argv:
        return json.loads(pathlib.Path(sys.argv[sys.argv.index("--data") + 1]).read_text())["data"]
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": QUERY}).encode(),
                                 {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.load(r)
    if d.get("errors"):
        sys.exit(f"GitHub refused the query: {d['errors']}")
    return d["data"]


def picture(name, alt, href=None, full=True):
    a = html.escape(alt, quote=True)
    size = ' width="100%"' if full else ""
    p = "<picture>"
    if full:
        p += (f'<source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="{IMG}/{name}-phone-dark.svg">'
              f'<source media="(max-width: 600px)" srcset="{IMG}/{name}-phone-light.svg">')
    p += (f'<source media="(prefers-color-scheme: dark)" srcset="{IMG}/{name}-wide-dark.svg">'
          f'<img{size} align="top" alt="{a}" src="{IMG}/{name}-wide-light.svg"></picture>')
    return f'<a href="{href}">{p}</a>' if href else p


def main():
    data = fetch()
    cal = data["user"]["contributionsCollection"]["contributionCalendar"]
    days = [(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    total, seen = sum(v for _, v in days), ROOT / "build/total.txt"
    # A token that stops seeing private work would flatten the chart overnight: keep the old picture instead.
    if seen.exists() and total < int(seen.read_text()) * 0.5:
        sys.exit(f"Only {total} contributions, {seen.read_text().strip()} last time. Nothing changed.")
    seen.write_text(f"{total}\n")
    rows = [
        ("vajraquant", "VajraQuant", "Trades Indian index options. Agents run it, I design it.", SITE),
        ("arise", "Arise", "My training, food and sleep in one iPhone and Watch app.", SITE),
        ("pymusicdl", "pymusicdl", f"Songs and playlists from the terminal. {data['repository']['stargazerCount']} stars.",
         f"https://github.com/{USER}/pymusicdl"),
        ("offtheclock", "Off the clock", "Lifting, and k-dramas. Moon Lovers is a 10 out of 10.", None),
    ]
    links = [("website", "Website", SITE), ("linkedin", "LinkedIn", f"https://www.linkedin.com/in/{USER}/"),
             ("x", "X", f"https://x.com/{USER}")]
    img = ROOT / "img"
    for theme, c in THEMES.items():
        for size in W:
            put = lambda name, s: (img / f"{name}-{size}-{theme}.svg").write_text(s)
            put("hero", hero(c, size))
            put("chart", chart(c, size, days))
            for key, name, desc, href in rows:
                put(key, row(c, size, name, desc, href))
            if size == "wide":
                for key, name, _ in links:
                    put(key, link(c, size, name))
    md = ["<!-- Written by build/build.py. Change the text there. -->", "<p>",
          picture("hero", " ".join(HEAD["wide"]) + " " + INTRO),
          picture("chart", "Chart of contributions per day over the last 12 months"),
          *[picture(k, f"{n}: {d}", h) for k, n, d, h in rows],
          "</p>", "<p>", *[picture(k, n, h, full=False) for k, n, h in links], "</p>"]
    (ROOT / "README.md").write_text("\n".join(md) + "\n")


if __name__ == "__main__":
    main()
