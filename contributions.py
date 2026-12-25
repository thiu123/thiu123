"""Draws the last year of GitHub contributions as a skyline, into dist/.
.github/workflows/contributions.yml runs it every day.

    pip install uharfbuzz
    python contributions.py
"""
import os
import re
import urllib.request
from datetime import date
from pathlib import Path

from build import LIME, PAPER, lines, text

LOGIN = os.environ.get("GITHUB_REPOSITORY_OWNER", "thiu123")
OUT = Path(__file__).parent / "dist"
PANEL, MUTED = "#0c2119", "#9dbcae"
# Top colour by share of the busiest day
RAMP = ["#1a7a54", "#2ba673", "#6fdc9f", LIME]
EMPTY = "#17382b"


def parse(html):
    """[(date, count)], oldest first. shortcut: reads GitHub's public page, move to the GraphQL API if it changes."""
    tips = dict(re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)', html))
    days = []
    for cell in re.findall(r"<td[^>]*\bdata-date=[^>]*>", html):
        tip = tips[re.search(r'\bid="([^"]+)"', cell)[1]]
        count = re.match(r"([\d,]+) contribution", tip)
        assert count or tip.startswith("No contributions"), f"unexpected text: {tip}"
        days.append((date.fromisoformat(re.search(r'data-date="([^"]+)"', cell)[1]),
                     int(count[1].replace(",", "")) if count else 0))
    days.sort()
    # Failing here keeps yesterday's graph instead of publishing a wrong one
    total = int(re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)[1].replace(",", ""))
    assert len(days) >= 365 and sum(n for _, n in days) == total, "GitHub's page has changed"
    return days


def longest_streak(days):
    best = run = 0
    for _, count in days:
        run = run + 1 if count else 0
        best = max(best, run)
    return best


def shade(color, amount):
    return "#" + "".join(f"{round(int(color[i:i + 2], 16) * amount):02x}" for i in (1, 3, 5))


def skyline(file, days, period, w, h, pad, x0, y0, week, day, tallest, number, stats_x, stats_y, stats_gap):
    """`week` and `day` are the screen steps (x, y) for one week along and one day down."""
    peak = max(max(n for _, n in days), 1)
    start = days[0][0]

    def at(across, down, up=0.0):
        return f"{x0 + across * week[0] + down * day[0]:.1f} {y0 + across * week[1] + down * day[1] - up:.1f}"

    def tile(when):
        across, down = divmod((when - start).days, 7)
        a, b, c, d = across + 0.08, across + 0.92, down + 0.08, down + 0.92
        return f"M{at(a, c)}L{at(b, c)}L{at(b, d)}L{at(a, d)}Z"

    def tower(when, count):
        across, down = divmod((when - start).days, 7)
        a, b, c, d = across + 0.08, across + 0.92, down + 0.08, down + 0.92
        up = 5 + (tallest - 5) * (count / peak) ** 0.75
        top = f'M{at(a, c, up)}L{at(b, c, up)}L{at(b, d, up)}L{at(a, d, up)}Z'
        color = RAMP[min(int(count / peak * len(RAMP)), len(RAMP) - 1)]
        origin = at(a, d).replace(" ", "px ") + "px"
        return (f'<g class="up" style="transform-origin:{origin};animation-delay:{0.3 + across * 0.022:.2f}s">'
                f'<path fill="{color}" d="{top}"/>'
                f'<path fill="{shade(color, 0.72)}" d="M{at(a, d, up)}L{at(b, d, up)}L{at(b, d)}L{at(a, d)}Z"/>'
                f'<path fill="{shade(color, 0.5)}" d="M{at(a, c, up)}L{at(a, d, up)}L{at(a, d)}L{at(a, c)}Z"/></g>')

    # Back to front: later weeks are further away, later days are nearer
    order = sorted(days, key=lambda item: (-((item[0] - start).days // 7), (item[0] - start).days % 7))
    ground = "".join(tile(when) for when, _ in days)
    towers = "".join(tower(*item) for item in order if item[1])

    months = ""
    for when, _ in days:
        across = (when - start).days // 7
        if when.day == 1 and across * week[0] < (days[-1][0] - start).days // 7 * week[0] - 20:
            months += lines([when.strftime("%b")], x0 + across * week[0] + 7 * day[0],
                            y0 + across * week[1] + 7 * day[1] + 16, 12, 1)

    total = sum(n for _, n in days)
    weeks = {}
    for when, count in days:
        weeks[(when - start).days // 7] = weeks.get((when - start).days // 7, 0) + count
    facts = [(sum(1 for _, n in days if n), ("active", "days")), (longest_streak(days), ("days in", "a row")),
             (max(weeks.values()), ("in the", "best week"))]
    big = lines([str(total)], pad, pad + number * 0.72, number, 1, weight=600, tracking=-0.045)
    caption = lines([f"contributions in the last {period}"], pad, pad + number * 0.72 + 28, 17, 1)
    for i, (value, words) in enumerate(facts):
        x = stats_x + i * stats_gap
        big += lines([str(value)], x, stats_y, 30, 1, weight=600, tracking=-0.03)
        caption += lines(words, x, stats_y + 21, 14, 1.25)
        assert max(text(word, x, 0, 14)[1] for word in words) <= w - pad + 1, f"{file}: {words} does not fit"

    label = f"{total} contributions in the last {period}, " + ", ".join(f"{value} {' '.join(words)}" for value, words in facts)
    still = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">
<style></style>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="13.5" fill="{PANEL}" stroke="#808a85" stroke-opacity=".35"/>
<path fill="{EMPTY}" d="{ground}"/>
{towers}
<path fill="{PAPER}" d="{big}"/><path fill="{MUTED}" d="{caption}{months}"/>
</svg>
"""
    rise = ".up{animation:up .7s cubic-bezier(.16,1,.3,1) both}@keyframes up{from{transform:scaleY(0)}}"
    (OUT / f"{file}-still.svg").write_text(still, encoding="utf-8")
    (OUT / f"{file}.svg").write_text(still.replace("<style></style>", f"<style>{rise}</style>"), encoding="utf-8")


if __name__ == "__main__":
    assert longest_streak([(0, n) for n in (1, 1, 0, 2, 1, 3, 0)]) == 3
    with urllib.request.urlopen(f"https://github.com/users/{LOGIN}/contributions", timeout=30) as page:
        year = parse(page.read().decode())
    OUT.mkdir(exist_ok=True)
    # Columns are whole weeks, starting on a Sunday like GitHub's own graph
    half = year[-(25 * 7 + (year[-1][0] - year[0][0]).days % 7 + 1):]
    skyline("contributions", year, "year", 840, 400, 40, 36, 306, (13.5, -3.7), (6.6, 7.4), 96, 76, 500, 312, 112)
    skyline("contributions-narrow", half, "6 months", 360, 452, 24, 22, 278, (10.4, -3.4), (5.8, 7), 84, 60, 24, 388, 108)
    print(sum(n for _, n in year), "contributions drawn")
