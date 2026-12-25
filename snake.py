"""Redraws the snake game from Platane/snk so it is light to run, from raw/ into dist/.

The original runs an animation on every cell all the time. Here a cell only wakes when it is eaten,
which leaves four moving parts and about a third of the work for the visitor's graphics card.
"""
import re
from pathlib import Path

CELL, START = 16, 1  # seconds at rest, while the page around it is still loading


def snake(svg, still=False):
    colors = dict(re.findall(r"--(\w+):([^;}]+)", svg))
    length = int(re.search(r"none (\d+)ms", svg)[1]) / 1000
    eaten = {name: float(at) / 100 * length for name, at in re.findall(r"@keyframes (c\w+)\{([\d.]+)%", svg)}
    level = dict(re.findall(r"\.c\.(c\w+)\{fill:var\(--(c\d)\)", svg))
    cells = re.findall(r'<rect class="c(?: (c\w+))?" x="([\d.]+)" y="([\d.]+)"', svg)
    parts = re.findall(r'<rect class="s s(\d)" ([^>]*?)/?>', svg)
    # Failing here keeps yesterday's picture instead of publishing a broken one
    assert len(cells) >= 365 and len(parts) == 4 and {c for c, _, _ in cells if c} == set(eaten) == set(level), "snk's output has changed"

    def square(x, y, fill, inside=""):
        return f'<rect x="{x}" y="{y}" width="12" height="12" rx="2" fill="{fill}">{inside}</rect>'

    body = "".join(square(x, y, colors["ce"]) for _, x, y in cells)
    if not still:
        body += f'<g><set id="lap" attributeName="display" to="inline" begin="{START}s;lap.end" dur="{length}s"/></g>'
    for name, x, y in cells:
        if name:
            at = eaten[name]
            gone = f'<set attributeName="display" to="none" begin="lap.begin+{at:.2f}s" dur="{length - at:.2f}s"/>'
            body += square(x, y, colors[level[name]], "" if still else gone)

    for number, shape in parts:
        track = {}
        for keys, x, y in re.findall(r"([\d.%,]+)\{transform:translate\((-?[\d.]+)(?:px)?,(-?[\d.]+)(?:px)?\)\}",
                                     re.search(rf"@keyframes s{number}\{{(.*?\}})\}}", svg)[1]):
            track.update({float(key[:-1]) / 100: f"{x} {y}" for key in keys.split(",")})
        stops = sorted(track.items())
        stops = [(0.0, stops[0][1])] * (stops[0][0] > 0) + stops + [(1.0, stops[-1][1])] * (stops[-1][0] < 1)
        move = (f'<animateTransform attributeName="transform" type="translate" begin="lap.begin" dur="{length}s" '
                f'keyTimes="{";".join(f"{at:.4f}" for at, _ in stops)}" values="{";".join(place for _, place in stops)}"/>')
        body += f'<rect {shape} fill="{colors["cs"]}" transform="translate({stops[0][1]})">{"" if still else move}</rect>'

    # The grid starts at the text's left edge; the snake also leaves it by a row above and two columns to the right
    w = max(float(x) for _, x, _ in cells) + 3 * CELL
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 {-CELL - 4} {w:g} {8 * CELL + 6}" width="{w:g}" height="{8 * CELL + 6}">'
            f"<desc>Snake game by https://github.com/Platane/snk</desc>{body}</svg>\n")


if __name__ == "__main__":
    here = Path(__file__).parent
    (here / "dist").mkdir(exist_ok=True)
    for file in sorted((here / "raw").glob("*.svg")):
        out = snake(file.read_text(encoding="utf-8"), still="still" in file.stem)
        (here / "dist" / file.name).write_text(out, encoding="utf-8")
        print(f"{file.name}: {len(out) // 1024} KB")
