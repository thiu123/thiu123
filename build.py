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
ROLE = "Frontend Developer in Ho Chi Minh City"
TYPED = ["Passionate about VueJS & TypeScript", "Always learning new technologies"]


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


def typed(theme, y, size):
    """Types each line, holds it, then deletes it. One shared clock keeps the text and the caret in step."""
    type_, hold, delete, gap = 0.06, 2.6, 0.025, 0.4
    ends = [[text(line[:n], 1, 0, size, tracking=-0.02)[1] if n else 0 for n in range(len(line) + 1)] for line in TYPED]
    clock, frames = 0.0, []  # (time, line, width)
    for i, widths in enumerate(ends):
        for width in widths:
            frames.append((clock, i, width))
            clock += type_
        clock += hold
        for width in reversed(widths[:-1]):
            frames.append((clock, i, width))
            clock += delete
        clock += gap

    def animate(attribute, values):
        return (f'<animate attributeName="{attribute}" calcMode="discrete" dur="{clock:.2f}s" repeatCount="indefinite" '
                f'keyTimes="{";".join(f"{t / clock:.4f}" for t, *_ in frames)}" '
                f'values="{";".join(f"{v:.1f}" for v in values)}"/>')

    moving = "".join(
        f'<clipPath id="c{i}"><rect y="{y - size}" width="0" height="{size * 1.5}">'
        f'{animate("width", [w if n == i else 0 for _, n, w in frames])}</rect></clipPath>'
        f'<path clip-path="url(#c{i})" fill="{ACCENT[theme]}" d="{lines([line], 1, y, size, 1, tracking=-0.02)}"/>'
        for i, line in enumerate(TYPED))
    caret = (f'<rect y="{y - size * 0.8:.1f}" width="2" height="{size}" fill="{ACCENT[theme]}">'
             f'{animate("x", [w + 4 for *_, w in frames])}</rect>')
    return moving + caret


def hero(name, ink, muted, last_line):
    """Narrow enough to stay readable when a phone scales it down."""
    w = 440
    assert max(text(string, 1, 0, size, tracking=-0.02)[1] for string, size in
               [(GREETING, 80), (ROLE, 22), *((line, 20) for line in TYPED)]) <= w - 8
    svg(f"hero-{name}.svg", w, 160, f"{GREETING} {ROLE}. {'. '.join(TYPED).replace('&', 'and')}.",
        f'<path fill="{ink}" d="{lines([GREETING], 1, 74, 84, 1, tracking=-0.05)}"/>'
        f'<path fill="{muted}" d="{lines([ROLE], 1, 116, 22, 1, tracking=-0.02)}"/>{last_line}')


# ── Stack: brand colours on the icons, so the names can stay plain ───────────
# Version 11 is the last with both the LinkedIn and the VS Code logo
def icon(slug, x, y, size, fill):
    url = f"https://cdn.jsdelivr.net/npm/simple-icons@11/icons/{slug}.svg"
    path = re.search(r' d="([^"]+)"', fetch(f"{slug}.svg", url).read_text(encoding="utf-8"))[1]
    return f'<path fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({size / 24:.3f})" d="{path}"/>'


BLACK = (INK["light"], INK["dark"])
# name, icon, its colour on light and on dark
STACK = {
    "Frontend": [
        ("VueJS", "vuedotjs", ("#2f9e6e", "#42b883")), ("NuxtJS", "nuxt", ("#00b86b", "#00dc82")),
        ("React", "react", ("#0b8fb3", "#61dafb")), ("Next.js", "nextdotjs", BLACK),
        ("TypeScript", "typescript", ("#3178c6", "#4a90dc")), ("Tailwind", "tailwindcss", ("#0891b2", "#38bdf8")),
        ("Bootstrap", "bootstrap", ("#7952b3", "#a07fd6")),
    ],
    "Backend & Database": [
        ("NodeJS", "nodedotjs", ("#417e38", "#6cc24a")), ("ExpressJS", "express", BLACK),
        ("NestJS", "nestjs", ("#e0234e", "#f0476c")), ("MongoDB", "mongodb", ("#3f9142", "#5bb75e")),
    ],
    "Tools": [
        ("Git", "git", ("#f05032", "#f4694f")), ("GitHub", "github", BLACK),
        ("Figma", "figma", ("#e5492a", "#f4694f")), ("VS Code", "visualstudiocode", ("#007acc", "#3ba0e6")),
    ],
}


def stack(theme, title, items):
    """The three groups sit side by side on a desktop and one below the other on a phone."""
    size, w, column = 15, 230, 114
    label = title.replace("&", "&amp;")
    body = f'<path fill="{INK[theme]}" d="{text(title, 0, 15, 16, weight=600, tracking=-0.01)[0]}"/>'
    for i, (name, slug, colors) in enumerate(items):
        x, y = i % 2 * column, 46 + i // 2 * 32
        outline, end = text(name, x + 26, y + size * 0.36, size, tracking=-0.01)
        assert end <= x + column - 6, f"{name} does not fit"
        body += icon(slug, x, y - size * 0.6, size * 1.2, colors[theme == "dark"])
        body += f'<path fill="{INK[theme]}" d="{outline}"/>'
    svg(f"stack-{title.split()[0].lower()}-{theme}.svg", w, 46 + (len(items) + 1) // 2 * 32, f"{label}: {', '.join(item[0] for item in items)}", body)


# ── Buttons ──────────────────────────────────────────────────────────────────
def button(file, label, ink, fill="none", stroke="none", logo=None):
    h, size, pad = 44, 16, 20
    mark = icon(logo[0], pad - 2, 13, 18, logo[1]) if logo else ""
    outline, end = text(label, pad + 24 if logo else pad, 27.5, size, weight=600)
    w = round(end + pad)
    (OUT / file).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">'
        f'<rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="21.25" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
        f'{mark}<path fill="{ink}" d="{outline}"/></svg>\n', encoding="utf-8")


CONTACTS = [
    ("Email", "gmail", ("#ea4335", "#f2695e")), ("LinkedIn", "linkedin", ("#0a66c2", "#4a9be8")),
    ("Facebook", "facebook", ("#0866ff", "#4c92ff")), ("Instagram", "instagram", ("#e4405f", "#f0647e")),
]


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    button("button-portfolio.svg", "View portfolio", PAPER, fill=GREEN)
    # For visitors who turned animations off. One file for both themes, so its colours suit either
    hero("still", "#7b8580", "#7b8580", f'<path fill="#1f9466" d="{lines(TYPED[:1], 1, 148, 20, 1, tracking=-0.02)}"/>')
    for theme in INK:
        hero(theme, INK[theme], MUTED[theme], typed(theme, 148, 20))
        for title, items in STACK.items():
            stack(theme, title, items)
        button(f"button-cv-{theme}.svg", "Read my CV", INK[theme], stroke=LINE[theme])
        for label, slug, colors in CONTACTS:
            button(f"button-{label.lower()}-{theme}.svg", label, INK[theme], stroke=LINE[theme], logo=(slug, colors[theme == "dark"]))
    for made in sorted(OUT.iterdir()):
        print(f"{made.stat().st_size / 1024:6.0f} KB  {made.name}")
