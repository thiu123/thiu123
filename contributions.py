"""Draws the last year of GitHub contributions as a garden, into dist/.
.github/workflows/contributions.yml runs it every day.

    pip install uharfbuzz
    python contributions.py
"""
import math
import os
import re
import urllib.request
from datetime import date
from pathlib import Path

from build import INK, LINE, MUTED, lines, text

LOGIN = os.environ.get("GITHUB_REPOSITORY_OWNER", "thiu123")
OUT = Path(__file__).parent / "dist"
COLORS = {  # stem, second leaf, petals, heart of the blossom
    "light": ("#006a43", "#4fae82", "#f9b915", "#b3520a"),
    "dark": ("#3aa877", "#7fd6ad", "#ffc93c", "#b3520a"),
}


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


def garden(file, theme, days, period, w, tallest, notes):
    """One stem per week, one leaf per active day, and a mai blossom (yellow, five petals) on the busiest week."""
    stem, leaf, petal, heart = COLORS[theme]
    start, weeks = days[0][0], {}
    for when, count in days:
        weeks.setdefault((when - start).days // 7, []).append(count)
    totals = [sum(week) for week in weeks.values()]
    peak = max(totals)
    best = max(i for i, total in enumerate(totals) if total == peak) if peak else None
    edge, ground = 28, tallest + 36
    step = (w - 2 * edge) / (len(totals) - 1)

    plants, bloom = "", ""
    for i, week in weeks.items():
        x, active = edge + i * step, sum(1 for n in week if n)
        if not active:
            plants += f'<circle cx="{x:.1f}" cy="{ground - 3}" r="1.5" fill="{LINE[theme]}"/>'
            continue
        up = max(tallest * (totals[i] / peak) ** 0.8, 10 + active * 7)
        lean = math.sin(i * 2.4) * up * 0.07

        def along(t):
            """A point on the stem, which bends over towards its tip."""
            return x + lean * t * t, ground - up * t

        tip = along(1)
        shape = f'<path d="M{x:.1f} {ground}Q{x:.1f} {ground - up / 2:.1f} {tip[0]:.1f} {tip[1]:.1f}" stroke="{stem}" stroke-width="1.8" stroke-linecap="round" fill="none"/>'
        size = min(step * 0.62, 10)
        for n in range(active):
            # The last leaf closes the tip, unless the blossom sits there
            t = (n + 1) / (active + (i == best))
            lx, ly = along(t)
            turn = (-1) ** (n + i) * (18 if t == 1 else 52)
            shape += (f'<path fill="{leaf if n % 2 else stem}" transform="translate({lx:.1f} {ly:.1f}) rotate({turn}) scale({size / 10:.2f})" '
                      f'd="M0 1C-4.5 -2 -4 -8 0 -12C4 -8 4.5 -2 0 1Z"/>')
        delay = 0.2 + i / len(totals) * 1.1
        plants += f'<g class="grow" style="transform-origin:{x:.1f}px {ground}px;animation-delay:{delay:.2f}s">{shape}</g>'
        if i == best:
            petals = "".join(f'<path transform="rotate({k * 72})" d="M0 0C-12 -5 -11 -20 0 -19C11 -20 12 -5 0 0Z"/>' for k in range(5))
            threads = "".join(f'<circle cx="{5.6 * math.sin(k * math.pi / 4):.1f}" cy="{5.6 * math.cos(k * math.pi / 4):.1f}" r="1.1"/>' for k in range(8))
            bloom = (f'<g transform="translate({tip[0]:.1f} {tip[1]:.1f})"><g transform="scale(1.35)"><g class="bloom"><g fill="{petal}">{petals}</g>'
                     f'<g fill="{heart}"><circle r="2.4"/>{threads}</g></g></g></g>')

    months = ""
    for when, _ in days:
        x = edge + (when - start).days // 7 * step
        if when.day == 1 and x < w - 40:
            months += text(when.strftime("%b"), x - 4, ground + 22, 13)[0]

    title = f"{sum(totals)} contributions in the last {period}"
    title_y = ground + 62
    assert max(text(line, 0, 0, 16)[1] for line in notes) <= w, f"{file}: caption does not fit"
    h = title_y + 4 + len(notes) * 24 + 20
    still = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{title}. {' '.join(notes)}">
<style></style>
<path d="M0 {ground}H{w}" stroke="{LINE[theme]}" stroke-width="1.5"/>
{plants}{bloom}
<path fill="{INK[theme]}" d="{lines([title], 0, title_y, 20, 1, weight=600, tracking=-0.02)}"/>
<path fill="{MUTED[theme]}" d="{months}{lines(notes, 0, title_y + 26, 16, 1.5)}"/>
</svg>
"""
    motion = (".grow{animation:grow .9s cubic-bezier(.16,1,.3,1) both}.bloom{animation:bloom .8s cubic-bezier(.16,1,.3,1) 1.7s both}"
              "@keyframes grow{from{transform:scale(0)}}@keyframes bloom{from{transform:scale(0) rotate(-70deg)}}")
    (OUT / f"{file}-{theme}-still.svg").write_text(still, encoding="utf-8")
    (OUT / f"{file}-{theme}.svg").write_text(still.replace("<style></style>", f"<style>{motion}</style>"), encoding="utf-8")


if __name__ == "__main__":
    assert longest_streak([(0, n) for n in (1, 1, 0, 2, 1, 3, 0)]) == 3
    with urllib.request.urlopen(f"https://github.com/users/{LOGIN}/contributions", timeout=30) as page:
        year = parse(page.read().decode())
    OUT.mkdir(exist_ok=True)
    # Columns are whole weeks, starting on a Sunday like GitHub's own graph
    half = year[-(25 * 7 + (year[-1][0] - year[0][0]).days % 7 + 1):]
    for theme in COLORS:
        garden("garden", theme, year, "year", 840, 170,
               ["Each stem is a week, each leaf an active day. The flower is my busiest week."])
        garden("garden-narrow", theme, half, "6 months", 360, 150,
               ["Each stem is a week, each leaf an active", "day. The flower is my busiest week."])
    print(sum(n for _, n in year), "contributions drawn")
