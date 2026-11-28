"""Render assets/neofetch.svg from live GitHub data.

Static lines live in PROFILE and SECTIONS below. "building", "stars" and
"commits" come from the GitHub API on every run.

A public repo counts when it is not a fork, not archived, has a
description, and does not carry the `hide-from-profile` topic. The two
newest are shown under "building".

Run locally with GITHUB_TOKEN set, or with the gh CLI logged in.
Python 3.9+, standard library only.
"""

import base64
import json
import os
import subprocess
import urllib.request
from html import escape
from pathlib import Path

USER = "berkay-digital"
HIDE_TOPIC = "hide-from-profile"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "neofetch.svg"
FONT = ROOT / "assets" / "fonts" / "JetBrainsMono.woff2"

PROFILE = [
    ("os", "poland, utc+1"),
    ("role", "software engineering student"),
    ("langs", "typescript, python, rust, lua"),
    ("stack", "react, tanstack, tailwind, docker"),
]

SECTIONS = [
    ("hardware", [
        ("laptop", "macbook, apple silicon"),
        ("desktop", "windows gaming pc"),
        ("printer", "modded ender-3"),
    ]),
    ("servers", [
        ("home", "minisforum mini pc, ryzen 5, 32 gb, on 24/7"),
        ("cloud", "hetzner vps"),
    ]),
]


# ------------------------------------------------------------------ data
def token():
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        return tok
    return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()


def api(path, body=None):
    req = urllib.request.Request(
        f"https://api.github.com{path}",
        data=json.dumps(body).encode() if body else None,
        headers={
            "Authorization": f"Bearer {token()}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "profile-neofetch",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch():
    repos, page = [], 1
    while True:
        batch = api(f"/users/{USER}/repos?type=owner&sort=created&direction=desc&per_page=100&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1

    own = [r for r in repos if not r["fork"]]
    stars = sum(r["stargazers_count"] for r in own)
    listed = [
        r["name"].lower()
        for r in own
        if not r["archived"]
        and (r.get("description") or "").strip()
        and r["name"].lower() != USER.lower()
        and HIDE_TOPIC not in r.get("topics", [])
    ]

    q = {"query": f'{{ user(login: "{USER}") {{ contributionsCollection {{ contributionCalendar {{ totalContributions }} }} }} }}'}
    commits = api("/graphql", q)["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    return listed[:2], stars, commits


# ------------------------------------------------------------------ svg
W = 1200
CH = 12.65  # JetBrains Mono advance at 21px
LINE = 34
KEY_X, VAL_X = 370, 520
MAX_CHARS = int((W - 40 - VAL_X) / CH)


def wrap(items):
    """Join names with commas, breaking onto new lines when a line gets too long."""
    lines, cur = [], ""
    for i, name in enumerate(items):
        part = name + ("," if i < len(items) - 1 else "")
        if cur and len(cur) + 1 + len(part) > MAX_CHARS:
            lines.append(cur)
            cur = part
        else:
            cur = f"{cur} {part}".strip()
    if cur:
        lines.append(cur)
    return lines or ["nothing public yet"]


def render(building, stars, commits):
    rows = [("head", None, None), ("rule", None, None)]
    rows += [("kv", k, v) for k, v in PROFILE]
    for i, line in enumerate(wrap(building)):
        rows.append(("kv", "building" if i == 0 else "", line))
    rows += [
        ("kv", "stars", f"{stars:,} across public repos"),
        ("kv", "commits", f"{commits:,} contributions this year"),
    ]
    for title, items in SECTIONS:
        rows += [("gap", None, None), ("section", title, None)]
        for i, (k, v) in enumerate(items):
            rows.append(("tree", ("└ " if i == len(items) - 1 else "├ ") + k, v))

    top = 172
    height = top + (len(rows) - 1) * LINE + 52
    t0, step = 1.6, 0.11

    body = []
    for i, (kind, k, v) in enumerate(rows):
        y = top + i * LINE
        d = f"{t0 + i * step:.2f}s"
        style = f'class="ln" style="animation-delay:{d}"'
        if kind == "head":
            body.append(
                f'<text x="{KEY_X}" y="{y}" {style}><tspan fill="#ffc53d" font-weight="700">berkay</tspan>'
                f'<tspan fill="#8b8fa3">@</tspan><tspan fill="#c58cff" font-weight="700">github</tspan></text>'
            )
        elif kind == "rule":
            body.append(f'<text x="{KEY_X}" y="{y - 6}" fill="#3d4450" {style}>-------------------</text>')
        elif kind == "kv":
            body.append(
                f'<text x="{KEY_X}" y="{y}" {style}><tspan fill="#ffc53d" font-weight="700">{escape(k)}</tspan>'
                f'<tspan x="{VAL_X}" fill="#d7dae0">{escape(v)}</tspan></text>'
            )
        elif kind == "section":
            body.append(f'<text x="{KEY_X}" y="{y}" fill="#c58cff" font-weight="700" {style}>{escape(k)}</text>')
        elif kind == "tree":
            body.append(
                f'<text x="{KEY_X}" y="{y}" {style}><tspan fill="#8b8fa3">{escape(k[:2])}</tspan>'
                f'<tspan fill="#ffc53d" font-weight="700">{escape(k[2:])}</tspan>'
                f'<tspan x="{VAL_X}" fill="#d7dae0">{escape(v)}</tspan></text>'
            )

    # pixel B logo
    glyph = ["111111100", "110000110", "110000110", "110000110", "111111100",
             "110000110", "110000011", "110000011", "110000011", "111111110"]
    colors = ["#ffc53d", "#ff9e3d", "#ff7a5c", "#e36aa0", "#c58cff", "#8f7bff"]
    cell, ox, oy = 22, 72, 150
    logo, n = [], 0
    for r, row in enumerate(glyph):
        for c, bit in enumerate(row):
            if bit == "1":
                col = colors[min(r * len(colors) // len(glyph), len(colors) - 1)]
                logo.append(
                    f'<rect x="{ox + c * cell}" y="{oy + r * cell}" width="{cell - 2}" height="{cell - 2}" '
                    f'fill="{col}" class="px" style="animation-delay:{1.0 + n * 0.018:.3f}s"/>'
                )
                n += 1

    font = base64.b64encode(FONT.read_bytes()).decode()
    cmd = "neofetch"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img" aria-label="neofetch for berkay">
<style>
@font-face{{font-family:'Mono';src:url(data:font/woff2;base64,{font}) format('woff2');font-weight:100 900;}}
text{{font:500 21px Mono,ui-monospace,monospace}}
@keyframes type{{from{{width:0}}to{{width:{len(cmd) * CH:.0f}px}}}}
@keyframes show{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes pop{{from{{opacity:0;transform:scale(.2)}}to{{opacity:1;transform:none}}}}
.ln{{opacity:0;animation:show .01s linear forwards}}
.px{{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .25s ease-out forwards}}
@media (prefers-reduced-motion:reduce){{.ln,.px{{animation:none;opacity:1}}#t rect{{animation:none;width:200px}}}}
</style>
<defs><clipPath id="t"><rect x="96" y="86" height="30" width="0" style="animation:type .7s steps({len(cmd)}) .3s forwards"/></clipPath></defs>
<rect x="1" y="1" width="{W - 2}" height="{height - 2}" rx="16" fill="#0d1117" stroke="#30363d" stroke-width="2"/>
<path d="M1 48V17A16 16 0 0 1 17 1H{W - 17}A16 16 0 0 1 {W - 1} 17V48Z" fill="#161b22"/>
<line x1="1" y1="48" x2="{W - 1}" y2="48" stroke="#30363d" stroke-width="2"/>
<circle cx="32" cy="24" r="8" fill="#ff5f57"/><circle cx="58" cy="24" r="8" fill="#febc2e"/><circle cx="84" cy="24" r="8" fill="#28c840"/>
<text x="{W / 2}" y="31" text-anchor="middle" fill="#8b8fa3" font-size="17">berkay@github: ~</text>
<text x="40" y="108" fill="#3fb950">❯</text>
<text x="66" y="108" fill="#58a6ff">~</text>
<g clip-path="url(#t)"><text x="96" y="108" fill="#e6edf3">{cmd}</text></g>
{"".join(logo)}
{"".join(body)}
</svg>
'''


def main():
    building, stars, commits = fetch()
    svg = render(building, stars, commits)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists() and OUT.read_text() == svg:
        print("unchanged")
        return
    OUT.write_text(svg)
    print(f"wrote {OUT.relative_to(ROOT)}: building={building} stars={stars} commits={commits}")


if __name__ == "__main__":
    main()
