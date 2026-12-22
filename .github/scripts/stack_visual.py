"""Render a monochrome profile stack and its public LeetCode summary."""

from html import escape
import json
from math import cos, exp, pi
from pathlib import Path

# Brand vector paths from Simple Icons v16 (CC0).
ICONS = json.loads(Path(__file__).with_name("stack-icons.json").read_text())
ICONS.update({
    "algorithms": ["M2 12 7 7l1.5 1.5L5 12l3.5 3.5L7 17zm20 0-5 5-1.5-1.5L19 12l-3.5-3.5L17 7zM13.5 4 16 4.7 10.5 20 8 19.3z"],
    "systems": ["M9 1h6v6h-2v3h8v4h-2v-2h-6v2h-2v-2H5v2H3v-4h8V7H9zM1 16h6v6H1zm8 0h6v6H9zm8 0h6v6h-6z"],
})
ROWS = [
    ("Languages", [("javascript", "JavaScript"), ("typescript", "TypeScript"), ("python", "Python"), ("mysql", "SQL"), ("html5", "HTML"), ("css", "CSS")]),
    ("Frontend", [("react", "React"), ("tailwindcss", "Tailwind CSS"), ("framer", "Framer Motion"), ("vite", "Vite")]),
    ("Backend & data", [("nodedotjs", "Node.js"), ("express", "Express.js"), ("mongodb", "MongoDB"), ("mongoose", "Mongoose")]),
    ("APIs & integrations", [("claude", "Claude API"), ("github", "GitHub API"), ("googlesheets", "Google Sheets API"), ("googleappsscript", "Google Apps Script"), ("jsonwebtokens", "JWT")]),
    ("Tooling", [("git", "Git"), ("githubactions", "GitHub Actions"), ("vercel", "Vercel")]),
    ("Foundations", [("algorithms", "Data Structures & Algorithms"), ("systems", "System Design")]),
]
VARIANTS = ("diagonal-glow", "row-glow", "icon-pulse", "soft-sweep")
WIDTH, HEIGHT = 1460, 566
BACKGROUNDS = {"github-dark": ("#0D1117", "#2A303A"), "indigo-slate": ("#1B1D2D", "#36394D")}


def render_stack(solved, streak, variant="diagonal-glow", preview_phase=None, *, background="github-dark"):
    if variant not in VARIANTS:
        raise ValueError(f"Unknown animation variant: {variant}")
    fill, border = BACKGROUNDS[background]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title description">',
        '<title id="title">Ankit Pandit’s tech stack</title>',
        '<desc id="description">' + escape("; ".join(f"{category}: " + ", ".join(label for _, label in items) for category, items in ROWS) + f". LeetCode: {solved} solved, {streak}-day max streak.") + '</desc>',
        '<defs><linearGradient id="sweep"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".075"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient><clipPath id="ripple-area"><rect x="230" y="40" width="1230" height="464"/></clipPath></defs>',
        f'<rect width="100%" height="100%" fill="{fill}"/>',
        f'<path d="M0 26H1460" stroke="{border}"/>',
        '<g font-family="system-ui, sans-serif">',
    ]

    def values(f):
        return ";".join(f"{f(i / 160):.4f}" for i in range(161))

    def animation(attr, f):
        if preview_phase is not None:
            return ""
        return f'<animate attributeName="{attr}" values="{values(f)}" dur="8s" repeatCount="indefinite"/>'

    def animated_group(f, contents):
        opacity = f(0 if preview_phase is None else preview_phase)
        return f'<g opacity="{opacity:.3f}">{animation("opacity", f)}{contents}</g>'

    def crest(t, y):
        return 80 + 2070 * t - .96 * (y - 85) + 20 * cos(y / 91 - 2 * pi * t)

    if variant == "diagonal-glow":
        # The same travelling crest drives the ribbon, text brightness, and zoom.
        def ribbon_path(t, offset):
            return " ".join(
                f"{'L' if i else 'M'}{crest(t, y) + offset:.2f} {y}"
                for i, y in enumerate(range(36, 512, 8))
            )

        parts.append('<g clip-path="url(#ripple-area)" aria-hidden="true" fill="none">')
        for offset, width, opacity in ((-94, 50, .023), (-20, 76, .029), (0, 31, .044), (5, 11, .068)):
            initial = ribbon_path(0 if preview_phase is None else preview_phase, offset)
            ripple = ""
            if preview_phase is None:
                paths = ";".join(ribbon_path(i / 160, offset) for i in range(161))
                ripple = f'<animate attributeName="d" values="{paths}" dur="8s" repeatCount="indefinite"/>'
            parts.append(f'<path d="{initial}" stroke="#d9e3eb" stroke-width="{width}" opacity="{opacity}">{ripple}</path>')
        parts.append('</g>')

    for row, (category, items) in enumerate(ROWS):
        y = 85 + row * 75
        parts.append(f'<text x="32" y="{y}" dominant-baseline="middle" fill="#909090" font-size="19" font-weight="500">{escape(category.upper())}</text>')
        x = 276
        row_parts = []
        for col, (icon, label) in enumerate(items):
            paths = "".join(f'<path d="{path}"/>' for path in ICONS[icon])
            icon_svg = f'<g transform="translate({x} {y-17}) scale(1.42)" fill="#b8b8b8">{paths}</g>'
            if variant == "icon-pulse":
                offset = row * .08 + col * .065
                icon_svg = animated_group(lambda t: .73 + .27 * (.5 + .5 * cos(2 * pi * (t - offset))) ** 5, icon_svg)
            item = icon_svg + f'<text x="{x+49}" y="{y}" dominant-baseline="middle" fill="#b3b3b3" font-size="21" letter-spacing=".22">{escape(label)}</text>'
            if variant == "diagonal-glow":
                def strength(t):
                    delta = x + 20 - crest(t, y)
                    main = exp(-(delta / 113) ** 2)
                    wake = .21 * exp(-((delta + 128) / 78) ** 2)
                    return 1 - (1 - main) * (1 - wake)

                def zoom(t):
                    return 1 + .075 * strength(t)

                scale = zoom(0 if preview_phase is None else preview_phase)
                pivot_x = x + 36
                scale_animation = (
                    f'<animateTransform attributeName="transform" type="scale" values="{values(zoom)}" dur="8s" repeatCount="indefinite"/>'
                    if preview_phase is None else ""
                )
                bright = item.replace("#b8b8b8", "#ffffff").replace("#b3b3b3", "#ffffff")
                halo = f'<circle cx="{x+17}" cy="{y}" r="24" fill="#ffffff" opacity=".16"/>'
                flare = animated_group(lambda t: .86 * strength(t), halo + bright)
                item = (
                    f'<g transform="translate({pivot_x} {y})"><g transform="scale({scale:.3f})">'
                    f'{scale_animation}<g transform="translate({-pivot_x} {-y})">{item}{flare}</g></g></g>'
                )
            row_parts.append(item)
            x += 102 + sum(6 if char in " .ilIjtf" else 11.8 if char in "MWmw" else 10.1 for char in label)
        contents = "".join(row_parts)
        if variant == "row-glow":
            offset = row / len(ROWS)
            def glow(t):
                delta = min(abs(t - offset), 1 - abs(t - offset))
                return .76 + .24 * exp(-(delta / .107) ** 2)
            contents = animated_group(glow, contents)
        parts.append(contents)

    parts.append(f'<text x="32" y="536" fill="#a5a5a5" font-size="21">{solved:,} LeetCode problems solved · {streak}-day max streak ↗</text></g>')
    if variant == "soft-sweep":
        def position(t):
            return -340 + (WIDTH + 330) * (.5 - .5 * cos(2 * pi * t))
        x = position(0 if preview_phase is None else preview_phase)
        parts.append(f'<rect x="{x:.3f}" y="38" width="210" height="465" fill="url(#sweep)">{animation("x", position)}</rect>')
    return "\n".join(parts) + "\n</svg>\n"
