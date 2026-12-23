"""Draws the SVG cards of the profile README. Standard library only.

GITHUB_TOKEN must be set. Activity comes from the GitHub API; the language
shares come from languages.json, because most of that work is in private
repositories that the API does not show.
"""
import datetime as dt
import json
import os
import pathlib
import urllib.request

USER = "Kiana8181"
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
THEMES = {
    "light": {"bg": "#f7f9f8", "line": "#dde3df", "ink": "#1b1f1d", "soft": "#5b655f", "accent": "#3b8a3e",
              "series": ["#3b8a3e", "#2a78d6", "#e8820c", "#d1477a", "#7a5cc7", "#98a39c"]},
    "dark": {"bg": "#151b23", "line": "#2d3640", "ink": "#eef2f0", "soft": "#a3aeb6", "accent": "#4fa352",
             "series": ["#4fa352", "#3987e5", "#d9790f", "#d55181", "#9085e9", "#75808a"]},
}
C = {}
FONT = "font-family=\"'Avenir Next','Segoe UI',Ubuntu,'Helvetica Neue',sans-serif\""


def query(text):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": text}).encode(),
        {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": USER},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    return body["data"]["user"]


def load_days():
    created = query('{user(login:"%s"){createdAt}}' % USER)["createdAt"]
    today = dt.datetime.now(dt.timezone.utc).date()
    parts = " ".join(
        'y%d: contributionsCollection(from:"%d-01-01T00:00:00Z",to:"%d-12-31T23:59:59Z")'
        "{contributionCalendar{weeks{contributionDays{date contributionCount}}}}" % (y, y, y)
        for y in range(int(created[:4]), today.year + 1)
    )
    days = {}
    for year in query('{user(login:"%s"){%s}}' % (USER, parts)).values():
        for week in year["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                date = dt.date.fromisoformat(day["date"])
                if date <= today:
                    days[date] = day["contributionCount"]
    last_year = query('{user(login:"%s"){contributionsCollection{contributionCalendar{totalContributions}}}}' % USER)
    total = last_year["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    return dict(sorted(days.items())), today, total


def svg(width, height, label, body, css=""):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{l}">'
        "<style>{c}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>"
        '<rect x=".5" y=".5" width="{iw}" height="{ih}" rx="12" fill="{bg}" stroke="{line}"/><g {f}>{b}</g></svg>\n'
    ).format(w=width, h=height, iw=width - 1, ih=height - 1, l=label, c=css, bg=C["bg"], line=C["line"], f=FONT, b=body)


def text(x, y, value, size, fill="ink", weight=400, anchor="start"):
    return '<text x="%s" y="%s" font-size="%s" font-weight="%s" fill="%s" text-anchor="%s">%s</text>' % (
        x, y, size, weight, C[fill], anchor, value)


def activity(days, today):
    start = today - dt.timedelta(days=52 * 7 - 1)
    weeks = [sum(days.get(start + dt.timedelta(days=w * 7 + d), 0) for d in range(7)) for w in range(52)]
    left, right, top, bottom = 58, 816, 84, 238
    peak = max(weeks) or 1
    step = next(s for s in (5, 10, 20, 25, 50, 100, 200, 500, 1000) if peak / s <= 4)
    ceiling = step * -(-peak // step)
    px = lambda i: left + (right - left) * i / 51
    py = lambda v: bottom - (bottom - top) * v / ceiling
    body = text(30, 42, "Contributions per week", 20, "ink", 600) + text(816, 42, "Last 12 months", 14, "soft", 400, "end")
    for v in range(0, ceiling + 1, step):
        body += '<path d="M%d %.1fH%d" stroke="%s"/>' % (left, py(v), right, C["line"]) + text(left - 12, "%.1f" % (py(v) + 5), v, 13, "soft", 400, "end")
    last = -9
    for w in range(52):
        day = start + dt.timedelta(days=w * 7)
        if (w == 0 or day.month != (day - dt.timedelta(days=7)).month) and w - last > 3 and w < 50:
            body += text("%.1f" % px(w), 264, day.strftime("%b"), 13, "soft", 400, "middle")
            last = w
    line = "M%.1f %.1f" % (px(0), py(weeks[0]))
    for i in range(1, 52):
        mid = (px(i - 1) + px(i)) / 2
        line += "C%.1f %.1f %.1f %.1f %.1f %.1f" % (mid, py(weeks[i - 1]), mid, py(weeks[i]), px(i), py(weeks[i]))
    body += '<path d="%sV%dH%dZ" fill="%s" fill-opacity=".12"/>' % (line, bottom, left, C["accent"])
    body += '<path class="draw" pathLength="1" d="%s" fill="none" stroke="%s" stroke-width="2" stroke-linejoin="round"/>' % (line, C["accent"])
    top_week = weeks.index(max(weeks))
    x, y = px(top_week), py(weeks[top_week])
    body += '<circle cx="%.1f" cy="%.1f" r="5" fill="%s" stroke="%s" stroke-width="2"/>' % (x, y, C["accent"], C["bg"])
    side = "end" if top_week > 40 else "start"
    body += text("%.1f" % (x - 12 if side == "end" else x + 12), "%.1f" % (y - 5), "%d in the busiest week" % weeks[top_week], 13, "ink", 500, side)
    css = "@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}.draw{stroke-dasharray:1;animation:draw 2.4s ease-out backwards}"
    return svg(846, 284, "Weekly GitHub contributions over the last 12 months", body, css)


def numbers(days, year):
    best = run = 0
    for count in days.values():
        run = run + 1 if count else 0
        best = max(best, run)
    rows = [("Contributions in the last year", year),
            ("Contributions since %d" % min(days).year, sum(days.values())), ("Longest streak, in days", best)]
    body = text(28, 42, "In numbers", 20, "ink", 600)
    for i, (label, value) in enumerate(rows):
        y = 92 + i * 48
        body += text(28, y, label, 15, "soft") + text(387, y, format(value, ","), 21, "ink", 600, "end")
        if i < 2:
            body += '<path d="M28 %dH387" stroke="%s"/>' % (y + 19, C["line"])
    return svg(415, 226, "GitHub contribution numbers", body)


def languages():
    data = json.loads((ROOT / "scripts" / "languages.json").read_text())
    langs = data["languages"]
    total = sum(langs.values())
    body = text(28, 42, "Languages in my commits", 20, "ink", 600)
    body += '<clipPath id="r"><rect x="28" y="62" width="359" height="14" rx="7"/></clipPath><g clip-path="url(#r)">'
    x = 28.0
    for color, count in zip(C["series"], langs.values()):
        w = 359 * count / total
        body += '<rect x="%.1f" y="62" width="%.1f" height="14" fill="%s" stroke="%s" stroke-width="2"/>' % (x, w, color, C["bg"])
        x += w
    body += "</g>"
    for i, (color, (name, count)) in enumerate(zip(C["series"], langs.items())):
        cx, y = 28 + 190 * (i % 2), 112 + 30 * (i // 2)
        body += '<circle cx="%d" cy="%d" r="6" fill="%s"/>' % (cx + 6, y - 5, color)
        body += text(cx + 20, y, name, 15) + text(cx + 169, y, "%.0f%%" % (100 * count / total), 15, "soft", 400, "end")
    body += text(28, 205, "%s commits, work projects included" % format(data["commits"], ","), 13, "soft")
    return svg(415, 226, "Languages in my commits: " + ", ".join("%s %.0f%%" % (k, 100 * v / total) for k, v in langs.items()), body)


if __name__ == "__main__":
    all_days, now, last_year = load_days()
    OUT.mkdir(exist_ok=True)
    for theme, colors in THEMES.items():
        C.update(colors)
        cards = {"activity": activity(all_days, now), "numbers": numbers(all_days, last_year), "languages": languages()}
        for name, card in cards.items():
            (OUT / ("%s-%s.svg" % (name, theme))).write_text(card)
