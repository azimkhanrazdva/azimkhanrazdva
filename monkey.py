"""A pixel monkey jumps over the last 13 weeks of a GitHub contribution graph and collects bananas.

    GITHUB_TOKEN=... python monkey.py LOGIN FOLDER

writes monkey-dark.svg and monkey-light.svg into the folder. One block is one day with contributions.
Needs only Python. The animation is CSS inside the picture, so it also moves in a README.
"""

import json
import os
import sys
import urllib.request
from datetime import date
from pathlib import Path

WEEKS, PITCH, WIDE, CELL, GAP, PIXEL = 13, 65, 58, 14, 3, 4
LEFT, GROUND, HEIGHT = 21, 238, 268
HOP, REST, OUT = 0.5, 0.14, 1.2  # seconds: a jump, a landing, the pause before the next round
THEMES = {
    "dark": (["#212830", "#0e4429", "#006d32", "#26a641", "#39d353"], "#9198a1"),
    "light": (["#dfe4ea", "#9be9a8", "#40c463", "#30a14e", "#216e39"], "#59636e"),
}
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
COLORS = {"b": "#4a2613", "m": "#9a5f39", "s": "#f5cfa2", "k": "#23120b", "y": "#ffd84d", "o": "#c7922b"}
STAND = """
.....bbbbbbb.....
...bbmmmmmmmb....
.bbmmssmmmssmb...
bssmsssssssssb...
bssmsskssskssb...
.bbmsskssskssb...
..bmsssssssssb...
..bbmskssskssb...
...bmsskkkssb....
b...bbbbbbbb.....
b..bmmsssmmb.....
.bbmmmsssmmmb....
..bmmmsssmbmb....
...bmmmmmmbsb....
...bmmbbmmb......
...bssb.bssb.....
"""
JUMP = """
.....bbbbbbb.....
...bbmmmmmmmb....
.bbmmssmmmssmb.bb
bssmsssssssssbbsb
bssmsskssskssbmmb
.bbmsskssskssmmb.
..bmsssssssssbb..
..bbmskssskssb...
...bmsskkkssb....
bb..bbbbbbbbb....
.bbbmmsssmmb.....
...bmmsssmmmb....
..bmmmsssmmmb....
.bmmbbmmmmmb.....
.bssb.bmmbb......
..bb..bssb.......
"""
BANANA = """
......oo
......yo
o....yyo
yo..yyyo
.yyyyyo.
..oooo..
"""


def sprite(rows: str) -> str:
    paths: dict[str, str] = {}
    for y, row in enumerate(rows.strip("\n").split("\n")):
        x = 0
        while x < len(row):
            n = 1
            while x + n < len(row) and row[x + n] == row[x]:
                n += 1
            if row[x] != ".":
                paths[row[x]] = paths.get(row[x], "") + f"M{x} {y}h{n}v1h-{n}z"
            x += n
    return "".join(f'<path d="{d}" fill="{COLORS[c]}"/>' for c, d in paths.items())


def fetch(login: str, token: str) -> list[dict]:
    """The weeks of the graph, each with its first day and the levels 0 to 4 of its days."""
    query = "query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionLevel}}}}}}"
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": {"login": login}}).encode(),
        {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "monkey"},
    )
    with urllib.request.urlopen(request, timeout=30) as answer:
        data = json.load(answer)
    if data.get("errors") or not data["data"]["user"]:
        raise SystemExit(f"GitHub did not return the graph of {login}: {data.get('errors')}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [{"start": week["contributionDays"][0]["date"], "levels": [LEVELS.index(day["contributionLevel"]) for day in week["contributionDays"]]} for week in weeks]


def build(theme: str, weeks: list[dict]) -> str:
    cells, ink = THEMES[theme]
    weeks = weeks[-WEEKS:]
    total = OUT + (len(weeks) + 1) * (HOP + REST)

    def pc(t: float) -> str:
        return f"{100 * t / total:.5g}%"

    stacks = [[level for level in w["levels"] if level] or [0] for w in weeks]
    tops = [GROUND - len(s) * (CELL + GAP) + GAP for s in stacks]
    middle = [LEFT + i * PITCH + WIDE / 2 for i in range(len(weeks))]
    stops = [(-60.0, 205.0), *zip(middle, tops, strict=True), (940.0, 205.0)]

    css, body, move, stand = "", "", [], []
    t = 0.0
    for i in range(len(stops) - 1):
        (x0, y0), (x1, y1) = stops[i], stops[i + 1]
        high = 34 + max(0.0, y0 - y1) * 0.35
        for k in range(9):
            u = k / 8
            y = y0 + (y1 - y0) * u - 4 * high * u * (1 - u)
            move.append(f"{pc(t + HOP * u)}{{transform:translate({x0 + (x1 - x0) * u:.1f}px,{y:.1f}px)}}")
        t += HOP
        stand.append((t, t + REST))
        t += REST
    move.append(f"to{{transform:translate({stops[-1][0]}px,{stops[-1][1]}px)}}")
    best = min(range(len(tops)), key=lambda i: tops[i])
    css += f".go{{transform:translate({middle[best]}px,{tops[best]}px)}}.jump{{opacity:0}}"
    css += "@keyframes go{" + "".join(move) + f"}}.go{{animation:go {total:.2f}s linear infinite}}"
    on = "".join(f"{pc(a)}{{opacity:1}}{pc(b)}{{opacity:0}}" for a, b in stand)
    off = "".join(f"{pc(a)}{{opacity:0}}{pc(b)}{{opacity:1}}" for a, b in stand)
    css += f"@keyframes stand{{0%{{opacity:0}}{on}}}@keyframes jump{{0%{{opacity:1}}{off}}}"
    css += f".stand{{animation:stand {total:.2f}s step-end infinite}}.jump{{animation:jump {total:.2f}s step-end infinite}}"

    month = ""
    for i, (w, stack) in enumerate(zip(weeks, stacks, strict=True)):
        x, hit = LEFT + i * PITCH, stand[i][0]
        blocks = "".join(
            f'<rect x="{x}" y="{GROUND - (j + 1) * (CELL + GAP) + GAP}" width="{WIDE}" height="{CELL}" rx="3" fill="{cells[level]}"/>'
            for j, level in enumerate(sorted(stack, reverse=True))
        )
        css += f"@keyframes c{i}{{0%,{pc(hit)}{{transform:none}}{pc(hit + 0.06)}{{transform:translateY(5px)}}{pc(hit + 0.22)},to{{transform:none}}}}.c{i}{{animation:c{i} {total:.2f}s linear infinite}}"
        body += f'<g class="c{i}">{blocks}</g>'
        if stack != [0]:
            css += (
                f"@keyframes b{i}{{0%,{pc(hit - 0.17)}{{opacity:1;transform:none}}{pc(hit)}{{opacity:0;transform:translateY(-16px) scale(1.5)}}"
                f"{pc(total - 0.5)}{{opacity:0;transform:scale(.3)}}to{{opacity:1;transform:none}}}}.b{i}{{animation:b{i} {total:.2f}s linear infinite;transform-origin:{x + WIDE / 2}px {tops[i] - 28}px}}"
            )
            body += f'<g class="b{i}"><g class="float"><g transform="translate({x + WIDE / 2 - 16} {tops[i] - 40}) scale(4)">{sprite(BANANA)}</g></g></g>'
        name = date.fromisoformat(w["start"]).strftime("%b")
        if name != month:
            body += f'<text x="{x}" y="258" fill="{ink}" font-family="-apple-system,\'Segoe UI\',Helvetica,Arial,sans-serif" font-size="12">{name}</text>'
            month = name
    css += "@keyframes float{50%{transform:translateY(-4px)}}.float{animation:float 1.6s ease-in-out infinite}"
    css += f"@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.b{best}{{opacity:0}}}}"
    monkey = f'<g class="go"><g transform="translate({-8 * PIXEL} {-16 * PIXEL}) scale({PIXEL})"><g class="jump">{sprite(JUMP)}</g><g class="stand">{sprite(STAND)}</g></g></g>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 {HEIGHT}" width="880" height="{HEIGHT}" role="img" '
        f'aria-label="A pixel monkey jumps over the contribution graph and collects bananas">\n<style>{css}</style>\n<g shape-rendering="crispEdges">{body}{monkey}</g></svg>\n'
    )


def main() -> None:
    if len(sys.argv) != 3 or not os.environ.get("GITHUB_TOKEN"):
        raise SystemExit("usage: GITHUB_TOKEN=... python monkey.py LOGIN FOLDER")
    weeks = fetch(sys.argv[1], os.environ["GITHUB_TOKEN"])
    folder = Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        (folder / f"monkey-{theme}.svg").write_text(build(theme, weeks), encoding="utf-8", newline="\n")
    print("days with contributions in each week:", [sum(1 for level in week["levels"] if level) for week in weeks[-WEEKS:]])


if __name__ == "__main__":
    main()
