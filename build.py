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
    "mono": "dmmono/DMMono-Regular.ttf",
    "serif": "tinos/Tinos-Regular.ttf",
    "serif-bold": "tinos/Tinos-Bold.ttf",
}

# The portfolio's tokens.css, converted from oklch to hex
GREEN = "#006a43"
PAPER = "#f8fbf9"
LIME = "#d8f36a"
# Rings behind the hero, outermost first
RINGS = ["#005a39", GREEN, "#00744a", "#007e51"]

NAME = "Bui Trung Hieu"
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


# ── Hero: an unstyled <h1> becomes the finished design, one CSS line at a time ──
def morph(steps, times, total):
    """One path moving through `steps`; times[i] is when the move to steps[i + 1] starts."""
    shapes = {"".join(c for c in d if c.isalpha()) for d in steps}
    assert len(shapes) == 1, "outlines must match to be animated"
    values, keys = [steps[0]], [0.0]
    for step, start in zip(steps[1:], times):
        values += [values[-1], step]
        keys += [start / total, (start + 0.5) / total]
    values.append(values[-1])
    keys.append(1)
    ease = ";".join(["0.16 1 0.3 1"] * (len(keys) - 1))
    return (f'<path class="live" d="{steps[-1]}"><animate attributeName="d" dur="{total:.2f}s" fill="freeze" '
            f'calcMode="spline" keySplines="{ease}" keyTimes="{";".join(f"{k:.4f}" for k in keys)}" '
            f'values="{";".join(values)}"/></path>')


def hero(file, w, h, pad, name_lines, name_size, name_y, role_size, role_y, code_x, code_y, code_size, clamp):
    css = [
        'font-family: "Wix Madefor Display";',
        f"font-size: {clamp};",
        "font-weight: 500;",
        "letter-spacing: -0.045em;",
        f"background: {GREEN};",
        f"color: {PAPER};",
    ]

    # Code: every character is a <use> that appears when it is "typed"
    advance, leading = text("0", 0, 0, code_size, "mono")[1], code_size * 1.65
    glyphs, code, values, caret, applied = {}, [], [], [], []

    def put(char, column, row, at=None, value=False):
        if char == " ":
            return
        ident = glyphs.setdefault(char, f"g{len(glyphs)}")
        typed = "" if at is None else f' class="t" style="animation-delay:{at:.2f}s"'
        if value:
            values.append(f'<use href="#{ident}" x="{code_x + column * advance:.1f}" y="{code_y + row * leading:.1f}"{typed}/>')
            return
        code.append(f'<use href="#{ident}" x="{code_x + column * advance:.1f}" y="{code_y + row * leading:.1f}"{typed}/>')

    for i, char in enumerate("h1 {"):
        put(char, i, 0)
    put("}", 0, len(css) + 1)
    clock = 1.0
    for row, line in enumerate(css, 1):
        for column, char in enumerate(line, 2):
            caret.append((clock, column, row))
            put(char, column, row, clock, value=column - 2 > line.index(":") and char != ";")
            clock += 0.028
        caret.append((clock, len(line) + 2, row))
        applied.append(clock + 0.1)
        clock += 0.75
    family, size, weight, spacing, background, color = applied
    total = clock + 0.4
    code_right = code_x + (max(map(len, css)) + 2) * advance
    assert code_right <= w - pad + 1, f"{file}: code is {code_right - w + pad:.0f}px too wide"

    def name(px, wght, tracking, y=name_y, split=name_lines):
        return lines(split, pad, y, px, 0.98, weight=wght, tracking=tracking)

    # Browser default: Times, bold, 2em
    raw_y = pad + 24
    steps = [
        name(32, 700, 0, raw_y, [NAME]),
        name(name_size, 700, 0),
        name(name_size, 500, 0),
        name(name_size, 500, -0.045),
    ]
    end = max(text(s, pad, 0, name_size, tracking=-0.045)[1] for s in name_lines)
    assert end <= w - pad + 1, f"{file}: name is {end - w + pad:.0f}px too wide"
    # The space holds no outline, so one line and two lines have the same commands
    name_moves = [size, weight, spacing]

    role = lines(ROLE, pad, role_y, role_size, 1.2, tracking=-0.02)
    role_raw = lines(ROLE, pad, role_y, 16, 1.2, face="serif")
    role_small = lines(ROLE, pad, role_y, 16, 1.2, tracking=-0.02)

    # The green spreads from the line that sets it
    cx, cy = code_x + 10 * advance, code_y + 5 * leading
    radius = max(((cx - x) ** 2 + (cy - y) ** 2) ** 0.5 for x in (0, w) for y in (0, h)) + 2

    rings = "".join(
        f'<circle class="flood" style="animation-delay:{background + i * 0.12:.2f}s" cx="{cx:.0f}" cy="{cy:.0f}" '
        f'r="{radius * share:.0f}" fill="{ring}"/>' for i, (ring, share) in enumerate(zip(RINGS, (1, 0.74, 0.5, 0.29))))

    keys = ";".join(f"{t / total:.4f}" for t, _, _ in [(0, 0, 0), *caret])
    first = caret[0]
    xs = ";".join(f"{code_x + c * advance:.1f}" for _, c, _ in [first, *caret])
    ys = ";".join(f"{code_y + r * leading - code_size * 0.85:.1f}" for _, _, r in [first, *caret])
    caret_svg = (
        f'<rect class="caret" width="1.5" height="{code_size * 1.1:.1f}">'
        f'<animate attributeName="x" dur="{total:.2f}s" fill="freeze" calcMode="discrete" keyTimes="{keys}" values="{xs}"/>'
        f'<animate attributeName="y" dur="{total:.2f}s" fill="freeze" calcMode="discrete" keyTimes="{keys}" values="{ys}"/></rect>')

    defs = "".join(f'<path id="{i}" d="{text(c, 0, 0, code_size, "mono")[0]}"/>' for c, i in glyphs.items())

    def write(name, style, content):
        (OUT / name).write_text(f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{NAME}. {' '.join(ROLE)}">
<style>{style}</style>
<defs><clipPath id="card"><rect width="{w}" height="{h}" rx="14"/></clipPath>{defs}</defs>
<g clip-path="url(#card)"><rect class="page" width="{w}" height="{h}"/>{rings}</g>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="13.5" fill="none" stroke="#808a85" stroke-opacity=".35"/>
<g class="all">{content}{"".join(code)}<g class="value">{"".join(values)}</g></g>
</svg>
""", encoding="utf-8")

    # Every element rests on its final look; the animations only supply the way there
    rest = f".page{{fill:var(--page,#fff)}}.all,.value{{color:{PAPER};fill:currentColor}}.value{{color:{LIME}}}"
    motion = f"""
svg{{--page:#fff;--ink:#000}}
@media (prefers-color-scheme:dark){{svg{{--page:#121212;--ink:#fff}}}}
.raw,.caret{{opacity:0}}
.all,.value{{animation:ink .4s ease-out {color:.2f}s both}}
.flood{{transform-origin:{cx:.0f}px {cy:.0f}px;animation:flood .8s cubic-bezier(.3,0,.2,1) both}}
.raw{{animation:off 1ms {family:.2f}s both}}
.live{{animation:on 1ms {family:.2f}s both}}
.t{{animation:on 1ms both}}
.caret{{animation:blink 1s step-end {total + 1:.0f}}}
@keyframes ink{{from{{color:var(--ink)}}}}
@keyframes flood{{from{{transform:scale(0)}}}}
@keyframes on{{from{{opacity:0}}}}
@keyframes off{{from{{opacity:1}}}}
@keyframes blink{{0%{{opacity:1}}50%{{opacity:.15}}}}
"""
    raw = lines([NAME], pad, raw_y, 32, 1, face="serif-bold") + role_raw
    write(f"{file}.svg", rest + motion,
          f'<path class="raw" d="{raw}"/>{morph(steps, name_moves, total)}'
          f'{morph([role_small, role], [size], total)}{caret_svg}')
    # Browsers do not reliably pass prefers-reduced-motion into images, so README.md picks this file instead
    write(f"{file}-still.svg", rest, f'<path d="{steps[-1]}{role}"/>')


# ── Stack: the three tools used daily get a tile in their own colours, the rest a row ──
def icon(slug, x, y, size, fill):
    url = f"https://cdn.jsdelivr.net/npm/simple-icons@15/icons/{slug}.svg"
    path = re.search(r' d="([^"]+)"', fetch(f"{slug}.svg", url).read_text(encoding="utf-8"))[1]
    return f'<path fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({size / 24:.3f})" d="{path}"/>'


DAILY = [  # name, icon, tile, icon colour, text colour
    ("Vue", "vuedotjs", "#42b883", "#35495e", "#0d2b20"),
    ("Nuxt", "nuxt", "#020420", "#00dc82", "#ffffff"),
    ("TypeScript", "typescript", "#3178c6", "#ffffff", "#ffffff"),
]
ALSO = [  # name, icon, colour on light, colour on dark
    ("React", "react", "#149eca", "#61dafb"),
    ("Next.js", "nextdotjs", "#111a16", "#edf2ef"),
    ("JavaScript", "javascript", "#e3c400", "#f7df1e"),
    ("Tailwind", "tailwindcss", "#06b6d4", "#38bdf8"),
    ("Pinia", "pinia", "#d9a400", "#ffd859"),
    ("NestJS", "nestjs", "#e0234e", "#f0476c"),
    ("Node.js", "nodedotjs", "#4a8f3b", "#6cc24a"),
    ("MongoDB", "mongodb", "#3f9143", "#4db552"),
    ("MySQL", "mysql", "#4479a1", "#6ba6d3"),
    ("Socket.IO", "socketdotio", "#111a16", "#edf2ef"),
]


def stack(file, dark, w, tile_h, name_size, columns, row_h, small):
    gap, body = 12 if columns > 2 else 8, ""
    tile_w = (w - 2 * gap) / 3
    for i, (name, slug, tile, mark, ink) in enumerate(DAILY):
        x, size = i * (tile_w + gap), tile_h * 0.5
        body += (f'<rect x="{x:.1f}" width="{tile_w:.1f}" height="{tile_h}" rx="14" fill="{tile}"/>'
                 + icon(slug, x + tile_w - size - tile_h * 0.13, tile_h * 0.13, size, mark)
                 + f'<path fill="{ink}" d="{lines([name], x + tile_h * 0.13, tile_h * 0.87, name_size, 1, weight=600, tracking=-0.03)}"/>')
    rows = -(-len(ALSO) // columns)
    for i, (name, slug, light, bright) in enumerate(ALSO):
        # Two columns read down, frontend left and backend right; five read across
        row, column = divmod(i, columns) if columns > 2 else (i % rows, i // rows)
        x, y = column * w / columns + 2, tile_h + 18 + (row + 0.5) * row_h
        body += icon(slug, x, y - small * 0.7, small * 1.4, bright if dark else light)
        label = text(name, x + small * 2, y + small * 0.36, small, weight=500, tracking=-0.01)[0]
        body += f'<path fill="{"#edf2ef" if dark else "#111a16"}" d="{label}"/>'
    h = tile_h + 18 + rows * row_h
    label = ", ".join(item[0] for item in [*DAILY, *ALSO])
    (OUT / file).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">{body}</svg>\n',
        encoding="utf-8")


def button(file, label, primary=False):
    h, size, pad = 44, 16, 20
    outline, end = text(label, pad, 27.5, size, weight=600)
    w = round(end + pad)
    fill, stroke = (GREEN, GREEN) if primary else ("#1d2622", "#46524c")
    (OUT / file).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">'
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{fill}" stroke="{stroke}"/>'
        f'<path fill="{PAPER}" d="{outline}"/></svg>\n', encoding="utf-8")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    hero("hero", 840, 420, 40, [NAME], 116, 136, 28, 344, 452, 206, 13.5, "clamp(3rem, 14vw, 7.25rem)")
    hero("hero-narrow", 360, 470, 24, ["Bui Trung", "Hieu"], 72, 82, 22, 206, 24, 284, 12, "clamp(3rem, 20vw, 7.25rem)")
    for theme in ("light", "dark"):
        stack(f"stack-{theme}.svg", theme == "dark", 840, 132, 30, 5, 48, 17)
        stack(f"stack-narrow-{theme}.svg", theme == "dark", 360, 104, 17, 2, 40, 16)
    button("button-portfolio.svg", "View portfolio", primary=True)
    button("button-cv.svg", "Read my CV")
    button("button-email.svg", "Email me")
    button("button-linkedin.svg", "LinkedIn")
    for made in sorted(OUT.iterdir()):
        print(f"{made.stat().st_size / 1024:6.0f} KB  {made.name}")
