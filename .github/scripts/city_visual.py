"""Refresh the contribution tiles and count in the animated city SVG."""

from datetime import timedelta
from math import log10, sin, tau
from re import compile

# Match the isometric geometry and palette used by the original city asset.
PALETTE = (
    ("#1e4489", "#122e60", "#10254d"),
    ("#216be2", "#184da7", "#123774"),
    ("#208aed", "#1462be", "#114896"),
    ("#19adfa", "#1283ce", "#0e599e"),
    ("#32cdff", "#0e9ce4", "#1166ac"),
)
GRID = compile(r'(?ms)^<g class="week"[^\n]*>\n.*?(?=^<g transform="translate\(430 385\) rotate\(22\)">)')
RECENT = compile(r'(?m)^<text id="recent-city-days"[^\n]*>.*?</text>\n')
TOTAL = compile(r'(class="fill-strong">)[\d,]+(?=</text>)')


def render_city(svg, days):
    last = max(days)
    first = last - timedelta(days=364)
    if any(first + timedelta(days=index) not in days for index in range(365)):
        raise ValueError("The city needs a complete 365-day calendar")
    sunday = first - timedelta(days=(first.weekday() + 1) % 7)
    weeks = ((last - sunday).days + 7) // 7
    tiles = []
    for week in range(weeks):
        tiles.append(f'<g class="week" style="animation-delay:{-6 + 6 * (week % 33) / 33:.3f}s">')
        for lane in range(7):
            index = 7 * week + lane
            day = sunday + timedelta(days=index)
            level, count = days[day] if first <= day <= last else (0, 0)
            top, left, right = PALETTE[level]
            height = log10(count / 20 + 1) * 144 + 3
            x = 140 + 20 * (week - lane)
            sway = min(19, 5 + count * .37) if count else 3.4
            y = 157.18 + 11.55 * (week + lane) - height + sway * sin(-tau * index / 231)
            delay = -6 + 6 * ((week / 60 + lane * .036) % 1)
            label = f"{day:%b %d}: {count} contributions" if first <= day <= last else "Calendar padding"
            tiles.extend((
                f'<g transform="translate({x} {y:.2f})"><title>{label}</title>',
                f'<path fill="{left}" d="M0 0l18 10.392v{height:.2f}l-18 -10.392z"/>',
                f'<path fill="{right}" d="M18 10.392L36 0v{height:.2f}l-18 10.392z"/>',
                f'<use xlink:href="#roof" fill="{top}" stroke="#0a2043" stroke-width=".65"/>',
                f'<use xlink:href="#roof" class="shine" opacity="0" fill="#c8f8ff" style="animation-delay:{delay:.3f}s"/>',
            ))
            if count:
                tiles.append(f'<path d="M0 0 18 10.392 36 0 M18 10.392v{height:.2f}" stroke="url(#rim)" fill="none" stroke-width="1.05"/>')
            tiles.append('</g>')
        tiles.append('</g>')
    total = sum(count for day, (_, count) in days.items() if first <= day <= last)
    updated, grids = GRID.subn(lambda _: '\n'.join(tiles) + '\n', svg)
    updated, totals = TOTAL.subn(lambda match: f'{match[1]}{total:,}', updated)
    if grids != 1 or totals != 1:
        raise ValueError("Could not locate the city grid and contribution total")
    recent_days = [last - timedelta(days=offset) for offset in range(3, -1, -1)]
    latest = " · ".join(f"{day:%b %d}: {days[day][1]:,}" for day in recent_days)
    label = f'<text id="recent-city-days" x="560" y="830" font-size="16" opacity=".8">{latest}</text>\n'
    updated = RECENT.sub("", updated)
    anchor = '<g transform="scale(1.333333)">'
    if updated.count(anchor) != 1:
        raise ValueError("Could not locate the city caption")
    return updated.replace(anchor, label + anchor)
