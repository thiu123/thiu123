"""Builds every image in assets/. Text becomes outlines, so it looks the same on every machine.
The contribution snake is separate: see .github/workflows/contributions.yml.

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
ACCENT = {"light": GREEN, "dark": "#5fcf9f"}
LINE = {"light": "#c9d2cd", "dark": "#3b4741"}

GREETING = "Hi, I’m Hieu."
ROLE = "Full-stack developer, frontend-focused."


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


def hero(theme):
    """Narrow enough to stay readable when a phone scales it down."""
    w = 440
    body = lines([GREETING], 1, 74, 84, 1, tracking=-0.05), lines([ROLE], 1, 118, 22, 1, tracking=-0.02)
    assert max(text(GREETING, 1, 0, 84, tracking=-0.05)[1], text(ROLE, 1, 0, 22, tracking=-0.02)[1]) <= w
    svg(f"hero-{theme}.svg", w, 128, f"{GREETING} {ROLE}",
        f'<path fill="{INK[theme]}" d="{body[0]}"/><path fill="{MUTED[theme]}" d="{body[1]}"/>')


# ── Stack: colour marks the tools used every day, the rest stay quiet ─────────
def icon(slug, x, y, size, fill):
    url = f"https://cdn.jsdelivr.net/npm/simple-icons@15/icons/{slug}.svg"
    path = re.search(r' d="([^"]+)"', fetch(f"{slug}.svg", url).read_text(encoding="utf-8"))[1]
    return f'<path fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({size / 24:.3f})" d="{path}"/>'


# name, icon, then colours for the tools used every day
FRONTEND = [
    ("Vue", "vuedotjs", {"light": "#2f9e6e", "dark": "#42b883"}),
    ("Nuxt", "nuxt", {"light": "#00b86b", "dark": "#00dc82"}),
    ("TypeScript", "typescript", {"light": "#3178c6", "dark": "#4a90dc"}),
    ("React", "react"), ("Next.js", "nextdotjs"), ("JavaScript", "javascript"),
    ("Tailwind", "tailwindcss"), ("Pinia", "pinia"),
]
BACKEND = [
    ("NestJS", "nestjs"), ("Node.js", "nodedotjs"), ("Socket.IO", "socketdotio"),
    ("MongoDB", "mongodb"), ("MySQL", "mysql"),
]

def stack(theme, file, title, items):
    """The two halves sit side by side on a desktop and one above the other on a phone."""
    size, body = 15, f'<path fill="{INK[theme]}" d="{text(title, 0, 15, 16, weight=600, tracking=-0.01)[0]}"/>'
    for i, (name, slug, *colors) in enumerate(items):
        x, y = i % 2 * 150, 44 + i // 2 * 30
        label, end = text(name, x + 25, y + size * 0.36, size, tracking=-0.01)
        assert end <= x + 140, f"{name} does not fit"
        body += icon(slug, x, y - size * 0.6, size * 1.2, colors[0][theme] if colors else MUTED[theme])
        body += f'<path fill="{INK[theme] if colors else MUTED[theme]}" d="{label}"/>'
    svg(f"{file}-{theme}.svg", 320, 160, f"{title}: {', '.join(item[0] for item in items)}", body)


# ── The numbers: the one place the brand green is used large ─────────────────
FACTS = [
    ("2 years", ["building frontends", "professionally"]), ("~90%", ["of the commits on", "a shop dashboard"]),
    ("20+", ["responsive website", "templates built"]), ("~4,000", ["clients on the platform", "those templates serve"]),
]


def facts(theme, file, pair):
    body = ""
    for i, (value, words) in enumerate(pair):
        x = i * 176
        assert max(text(word, x, 0, 14)[1] for word in words) <= x + 168, f"{words} does not fit"
        body += f'<path fill="{ACCENT[theme]}" d="{lines([value], x + 1, 34, 38, 1, weight=600, tracking=-0.04)}"/>'
        body += f'<path fill="{MUTED[theme]}" d="{lines(words, x + 1, 60, 14, 1.35)}"/>'
    svg(f"{file}-{theme}.svg", 346, 86, ", ".join(f"{value} {' '.join(words)}" for value, words in pair), body)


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
        hero(theme)
        facts(theme, "facts-work", FACTS[:2])
        facts(theme, "facts-reach", FACTS[2:])
        stack(theme, "stack-frontend", "Frontend", FRONTEND)
        stack(theme, "stack-backend", "Backend and data", BACKEND)
        for name, label in (("cv", "Read my CV"), ("email", "Email me"), ("linkedin", "LinkedIn")):
            button(f"button-{name}-{theme}.svg", label, INK[theme], stroke=LINE[theme])
    for made in sorted(OUT.iterdir()):
        print(f"{made.stat().st_size / 1024:6.0f} KB  {made.name}")
