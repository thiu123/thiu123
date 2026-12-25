"""Builds every image in assets/. Text becomes outlines, so it looks the same on every machine.
The contribution graph is separate: see contributions.py.

    pip install uharfbuzz
    python build.py
"""
import re
import tempfile
import urllib.request
from pathlib import Path

import uharfbuzz as hb

ROOT = Path(__file__).parent
OUT = ROOT / "assets"
CACHE = Path(tempfile.gettempdir()) / "github-profile-fonts"
FONTS = {
    "display": "wixmadefordisplay/WixMadeforDisplay%5Bwght%5D.ttf",
}

# The portfolio's tokens.css, converted from oklch to hex
GREEN = "#006a43"
PAPER = "#f8fbf9"
# Pictures have no background, so each comes in GitHub's light and dark theme
INK = {"light": "#111a16", "dark": "#edf2ef"}
MUTED = {"light": "#5c6963", "dark": "#93a19a"}
LINE = {"light": "#c9d2cd", "dark": "#3b4741"}

GREETING = "Hi, I’m Hieu."
ROLE = ["Full-stack developer,", "frontend-focused."]


# ── Text to outlines ─────────────────────────────────────────────────────────
def fetch(name, url):
    file = CACHE / name
    if not file.exists():
        CACHE.mkdir(exist_ok=True)
        file.write_bytes(urllib.request.urlopen(url, timeout=30).read())
    return file


def load(name):
    file = fetch(f"{name}.ttf", f"https://raw.githubusercontent.com/google/fonts/main/ofl/{FONTS[name]}")
    return hb.Face(hb.Blob.from_file_path(str(file)))


faces = {name: load(name) for name in FONTS}


class Pen:
    """Collects SVG path commands, scaled and moved into place."""

    def __init__(self, x, y, scale):
        self.x, self.y, self.scale, self.out = x, y, scale, []

    def _add(self, command, *points):
        self.out.append(command + " ".join(
            f"{self.x + px * self.scale:.1f} {self.y - py * self.scale:.1f}" for px, py in points))

    def moveTo(self, p): self._add("M", p)
    def lineTo(self, p): self._add("L", p)
    def qCurveTo(self, *p): self._add("Q", *p)
    def curveTo(self, *p): self._add("C", *p)
    def closePath(self): self.out.append("Z")
    def endPath(self): pass


def text(string, x, y, size, face="display", weight=500, tracking=0.0):
    """Returns (path data, x where the text ends)."""
    font = hb.Font(faces[face])
    if face == "display":
        font.set_variations({"wght": weight})
    buffer = hb.Buffer()
    buffer.add_str(string)
    buffer.guess_segment_properties()
    # Ligatures would change the outline count between animation steps
    hb.shape(font, buffer, {"liga": False, "calt": False})
    scale, out = size / faces[face].upem, []
    for info, pos in zip(buffer.glyph_infos, buffer.glyph_positions):
        pen = Pen(x + pos.x_offset * scale, y - pos.y_offset * scale, scale)
        font.draw_glyph_with_pen(info.codepoint, pen)
        out += pen.out
        x += pos.x_advance * scale + tracking * size
    return "".join(out), x - tracking * size


def lines(strings, x, y, size, leading, face="display", weight=500, tracking=0.0):
    """Left-aligned lines whose ink, not side bearing, starts at x."""
    font = hb.Font(faces[face])
    if face == "display":
        font.set_variations({"wght": weight})
    out = ""
    for i, string in enumerate(strings):
        bearing = font.get_glyph_extents(font.get_nominal_glyph(ord(string[0]))).x_bearing
        out += text(string, x - bearing * size / faces[face].upem, y + i * size * leading, size, face, weight, tracking)[0]
    return out


# ── Hero: a greeting straight on the page, no card ───────────────────────────
def svg(name, w, h, label, body):
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">{body}</svg>\n',
        encoding="utf-8")


def hero(file, theme, w, h, size, baseline, role, role_size, role_y):
    ink, muted = INK[theme], MUTED[theme]
    assert max(text(GREETING, 0, 0, size, tracking=-0.05)[1], *(text(r, 0, 0, role_size)[1] for r in role)) <= w
    svg(file, w, h, f"{GREETING} {' '.join(ROLE)}",
        f'<path fill="{ink}" d="{lines([GREETING], 1, baseline, size, 1, tracking=-0.05)}"/>'
        f'<path fill="{muted}" d="{lines(role, 1, role_y, role_size, 1.25, tracking=-0.02)}"/>')


# ── Stack: colour marks the tools used daily, the rest stay quiet ─────────────
def icon(slug, x, y, size, fill):
    url = f"https://cdn.jsdelivr.net/npm/simple-icons@15/icons/{slug}.svg"
    path = re.search(r' d="([^"]+)"', fetch(f"{slug}.svg", url).read_text(encoding="utf-8"))[1]
    return f'<path fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({size / 24:.3f})" d="{path}"/>'


DAILY = [  # name, icon, colour on light, colour on dark
    ("Vue", "vuedotjs", "#2f9e6e", "#42b883"),
    ("Nuxt", "nuxt", "#00b86b", "#00dc82"),
    ("TypeScript", "typescript", "#3178c6", "#4a90dc"),
]
ALSO = [
    ("React", "react"), ("Next.js", "nextdotjs"), ("JavaScript", "javascript"), ("Tailwind", "tailwindcss"),
    ("Pinia", "pinia"), ("NestJS", "nestjs"), ("Node.js", "nodedotjs"), ("MongoDB", "mongodb"),
    ("MySQL", "mysql"), ("Socket.IO", "socketdotio"),
]


def stack(file, theme, w, big, big_step, columns, row_h, small):
    """Daily tools sit `big_step` apart: beside each other when it is an x step, stacked when it is a y step."""
    body, (dx, dy) = "", big_step
    for i, (name, slug, *colors) in enumerate(DAILY):
        x, y = i * dx, big * 0.75 + i * dy
        body += icon(slug, x, y - big * 0.55, big * 1.1, colors[theme == "dark"])
        body += f'<path fill="{INK[theme]}" d="{text(name, x + big * 1.5, y + big * 0.36, big, tracking=-0.03)[0]}"/>'
    top, rows = big * 1.5 + 2 * dy + 20, -(-len(ALSO) // columns)
    for i, (name, slug) in enumerate(ALSO):
        # Two columns read down, frontend left and backend right; five read across
        row, column = divmod(i, columns) if columns > 2 else (i % rows, i // rows)
        x, y = column * w / columns, top + (row + 0.5) * row_h
        body += icon(slug, x, y - small * 0.6, small * 1.2, MUTED[theme])
        body += f'<path fill="{MUTED[theme]}" d="{text(name, x + small * 1.75, y + small * 0.36, small)[0]}"/>'
    svg(file, w, top + rows * row_h, ", ".join(item[0] for item in [*DAILY, *ALSO]), body)


def button(file, label, ink, fill="none", stroke="none"):
    h, size, pad = 44, 16, 20
    outline, end = text(label, pad, 27.5, size, weight=600)
    w = round(end + pad)
    (OUT / file).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">'
        f'<rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="21.25" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
        f'<path fill="{ink}" d="{outline}"/></svg>\n', encoding="utf-8")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    button("button-portfolio.svg", "View portfolio", PAPER, fill=GREEN)
    for theme in INK:
        hero(f"hero-{theme}.svg", theme, 840, 186, 124, 108, [" ".join(ROLE)], 30, 170)
        hero(f"hero-narrow-{theme}.svg", theme, 360, 164, 74, 64, ROLE, 24, 118)
        stack(f"tools-{theme}.svg", theme, 840, 30, (168, 0), 5, 40, 16)
        stack(f"tools-narrow-{theme}.svg", theme, 360, 26, (0, 46), 2, 38, 16)
        for name, label in (("cv", "Read my CV"), ("email", "Email me"), ("linkedin", "LinkedIn")):
            button(f"button-{name}-{theme}.svg", label, INK[theme], stroke=LINE[theme])
    for made in sorted(OUT.iterdir()):
        print(f"{made.stat().st_size / 1024:6.0f} KB  {made.name}")
