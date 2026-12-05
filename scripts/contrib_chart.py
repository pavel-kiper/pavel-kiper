#!/usr/bin/env python3
"""Monthly GitHub contribution chart (dark + light SVG) for the profile README.

Stdlib only. Data: GraphQL user(login).contributionsCollection.contributionCalendar,
one request per year (the API allows at most one year per window). Private work is
included only as anonymous counts, and only if "Include private contributions on my
profile" is on: the same numbers any visitor sees on the profile.

Env:  GITHUB_TOKEN or GH_TOKEN (any token; the built-in Actions token is enough).
Usage: contrib_chart.py [--login pavel-kiper] [--since 2018-11] [--out assets] [--data data]
Guard: exits 2 without writing if the new grand total is < 80% of the committed TSV total
       (protects against a token that cannot see private counts).
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}"""

THEMES = {
    "light": {"bar": "#40c463", "bar_partial": "#9be9a8", "trend": "#0969da", "grid": "#d0d7de", "text": "#57606a"},
    "dark": {"bar": "#26a641", "bar_partial": "#0e4429", "trend": "#79c0ff", "grid": "#30363d", "text": "#8b949e"},
}


def graphql(token, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-contrib-chart"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        sys.exit(f"GraphQL error: {body['errors']}")
    return body["data"]


def fetch_monthly(token, login, since, today):
    """Return {'YYYY-MM': count} from `since` (YYYY-MM) to the current month."""
    start = dt.date.fromisoformat(since + "-01")
    monthly = {}
    y = start.year
    while dt.date(y, 1, 1) <= today:
        frm = max(start, dt.date(y, 1, 1))
        to = min(today, dt.date(y, 12, 31))
        data = graphql(token, {"login": login, "from": f"{frm}T00:00:00Z", "to": f"{to}T23:59:59Z"})
        for week in data["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                d = dt.date.fromisoformat(day["date"])
                if frm <= d <= to:
                    key = d.strftime("%Y-%m")
                    monthly[key] = monthly.get(key, 0) + day["contributionCount"]
        y += 1
    # fill gaps so every month has a row
    out, cur = {}, start
    while cur <= today:
        k = cur.strftime("%Y-%m")
        out[k] = monthly.get(k, 0)
        cur = (cur.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return out


def rolling(values, n=3):
    return [sum(values[max(0, i - n + 1): i + 1]) / len(values[max(0, i - n + 1): i + 1]) for i in range(len(values))]


def nice_step(vmax):
    for s in (10, 20, 25, 50, 100, 200, 250, 500, 1000):
        if vmax / s <= 4:
            return s
    return 2000


def render(monthly, theme):
    c = THEMES[theme]
    W, H, L, R, T, B = 800, 230, 44, 10, 34, 28
    pw, ph = W - L - R, H - T - B
    months = list(monthly)
    vals = list(monthly.values())
    vmax = max(vals + [1])
    step = nice_step(vmax)
    top = step * -(-vmax // step)
    bw = pw / len(vals)
    y = lambda v: T + ph - v / top * ph  # noqa: E731
    first, last = months[0], months[-1]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        "<style>",
        "text{font:11px -apple-system,'Segoe UI',Helvetica,Arial,sans-serif;fill:%s}" % c["text"],
        ".title{font-size:13px;font-weight:600}",
        ".trend{fill:none;stroke:%s;stroke-width:2;stroke-linejoin:round;stroke-dasharray:1;"
        "animation:draw 2.2s ease .4s backwards}" % c["trend"],
        "@keyframes draw{from{stroke-dashoffset:1}}",
        "</style>",
        f'<text class="title" x="{L}" y="16">Contributions per month, {first[:4]}–{last[:4]}</text>',
        f'<text x="{W - R}" y="16" text-anchor="end">public + private (counts only) · line: 3-month average · updated {dt.date.today()}</text>',
    ]
    for v in range(0, top + 1, step):
        parts.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{c["grid"]}" stroke-width="1"/>')
        parts.append(f'<text x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{v}</text>')
    # bars, revealed left to right; the clip width attribute is the final state if SMIL never runs
    parts.append(f'<clipPath id="reveal"><rect x="{L}" y="0" width="{pw}" height="{H}">'
                 f'<animate attributeName="width" from="0" to="{pw}" dur="1.6s" fill="freeze"/></rect></clipPath>')
    parts.append('<g clip-path="url(#reveal)">')
    for i, (m, v) in enumerate(monthly.items()):
        if v == 0:
            continue
        fill = c["bar_partial"] if m == last else c["bar"]
        parts.append(f'<rect x="{L + i * bw + 0.5:.1f}" y="{y(v):.1f}" width="{max(bw - 1, 1):.1f}" '
                     f'height="{T + ph - y(v):.1f}" rx="1" fill="{fill}"><title>{m}: {v}</title></rect>')
    parts.append("</g>")
    pts = " ".join(f"{L + (i + 0.5) * bw:.1f},{y(v):.1f}" for i, v in enumerate(rolling(vals[:-1])))  # skip current, partial month
    parts.append(f'<polyline class="trend" pathLength="1" points="{pts}"/>')
    for i, m in enumerate(months):
        if m.endswith("-01"):
            x = L + i * bw
            parts.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{T + ph}" y2="{T + ph + 4}" stroke="{c["grid"]}"/>')
            parts.append(f'<text x="{x + 2:.1f}" y="{H - 8}">{m[:4]}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", default="pavel-kiper")
    ap.add_argument("--since", default="2018-11")
    ap.add_argument("--out", default="assets")
    ap.add_argument("--data", default="data")
    a = ap.parse_args()

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        sys.exit("Set GITHUB_TOKEN or GH_TOKEN")
    monthly = fetch_monthly(token, a.login, a.since, dt.date.today())
    total = sum(monthly.values())

    tsv = Path(a.data) / "contributions-monthly.tsv"
    if tsv.exists():
        old = sum(int(line.split("\t")[1]) for line in tsv.read_text().splitlines()[1:])
        if old and total < 0.8 * old:
            print(f"GUARD: new total {total} < 80% of committed total {old}. Token cannot see private counts? Not writing.",
                  file=sys.stderr)
            sys.exit(2)

    Path(a.out).mkdir(parents=True, exist_ok=True)
    Path(a.data).mkdir(parents=True, exist_ok=True)
    tsv.write_text("month\ttotal\n" + "".join(f"{m}\t{v}\n" for m, v in monthly.items()))
    for theme in THEMES:
        (Path(a.out) / f"contributions-{theme}.svg").write_text(render(monthly, theme))
    print(f"months={len(monthly)} total={total} max={max(monthly.values())}")


if __name__ == "__main__":
    main()
