"""Line charts drawn on the server as SVG.

Python works out every coordinate; the template only writes the <svg> tags.
The browser needs no JavaScript: hovering a point shows its value through the
SVG <title> element, and a <details> table lists the same numbers.
"""

import math
from datetime import date, timedelta

# Size of the drawing in SVG units. It scales to the panel width, so a wider
# drawing keeps the text the same size in a full-width panel.
WIDTH, HEIGHT = 760, 280
WIDE = 1100
LEFT, RIGHT, TOP, BOTTOM = 64, 24, 24, 40


def monday(d):
    return d - timedelta(days=d.weekday())


def nice_step(value):
    """Round a gridline step up to 1, 2, 2.5 or 5 times a power of ten."""
    if value <= 0:
        return 1
    power = 10 ** math.floor(math.log10(value))
    for step in (1, 2, 2.5, 5, 10):
        if value <= step * power:
            return step * power
    return 10 * power


def short_date(d):
    return f"{d:%b} {d.day}"


def format_value(value, unit, axis=False):
    if unit == "money":
        if axis and abs(value) >= 1000:
            return f"${value / 1000:,.0f}k"
        return f"${value:,.0f}"
    if unit == "hours":
        return f"{value:,.0f}" if axis else f"{value:,.1f} h"
    return f"{value:,.0f}"


def line_chart(rows, series, start, end, unit="count", cumulative=False,
               title="", summary="total", wide=True):
    """Build everything the line_chart macro needs.

    rows    query rows with a 'week' column (Monday, YYYY-MM-DD)
    series  [{"label", "keys": [column, ...], "style": "primary|secondary|tertiary",
              "dashed": bool}]; a series' value is the sum of its keys
    start, end  the period on screen (inclusive dates)
    summary "total" (sum of the series) or "last" (final value, for cumulative)
    """
    by_week = {r["week"]: r for r in rows}
    weeks = []
    w = monday(start)
    while w <= end:
        weeks.append(w)
        w += timedelta(days=7)

    # The first week may begin before the period; label it from the period start.
    labels = [short_date(max(w, start)) for w in weeks]

    values = []
    for s in series:
        running, line = 0, []
        for w in weeks:
            row = by_week.get(w.isoformat(), {})
            v = sum((row.get(k) or 0) for k in s["keys"])
            running = running + v if cumulative else v
            line.append(running)
        values.append(line)

    # Gridlines at round numbers: about four steps from zero to the top.
    highest = max((v for line in values for v in line), default=0)
    step = nice_step(highest / 4)
    if unit == "count":
        step = max(1, math.ceil(step))
    top = step * max(1, math.ceil(highest / step))
    width = WIDE if wide else WIDTH
    plot_w, plot_h = width - LEFT - RIGHT, HEIGHT - TOP - BOTTOM
    n = len(weeks)

    def x(i):
        return LEFT + (plot_w * i / (n - 1) if n > 1 else plot_w / 2)

    def y(v):
        return TOP + plot_h * (1 - v / top)

    grid = [{"y": round(y(step * k), 1), "label": format_value(step * k, unit, axis=True)}
            for k in range(round(top / step) + 1)]

    every = max(1, math.ceil(n / 7))
    xlabels = [{"x": round(x(i), 1), "label": labels[i]} for i in range(0, n, every)]

    # Weeks cut short by the period edges hold fewer days, so they read low.
    partial = []
    for w in (weeks[:1] + weeks[-1:] if n > 1 else weeks):
        first, last = max(w, start), min(w + timedelta(days=6), end)
        days = (last - first).days + 1
        if days < 7:
            partial.append(f"{short_date(first)}–{short_date(last)} ({days} day{'s' if days > 1 else ''})")

    out_series = []
    for s, line in zip(series, values):
        pts = [(round(x(i), 1), round(y(v), 1)) for i, v in enumerate(line)]
        total = line[-1] if summary == "last" else sum(line)
        out_series.append({
            "label": s["label"],
            "style": s.get("style", "secondary"),
            "dashed": s.get("dashed", False),
            "path": " ".join(f"{px},{py}" for px, py in pts),
            "area": (f"{pts[0][0]},{y(0):.1f} " + " ".join(f"{px},{py}" for px, py in pts)
                     + f" {pts[-1][0]},{y(0):.1f}") if pts else "",
            "points": [{"x": px, "y": py,
                        "title": f"Week of {labels[i]} · {s['label']}: {format_value(line[i], unit)}"}
                       for i, (px, py) in enumerate(pts)],
            "summary": format_value(total, unit),
        })

    # Call out the highest point of the main series (a running total's
    # highest point is simply its end, so it gets no callout).
    peak = None
    if values and n and max(values[0]) > 0 and not cumulative:
        i = max(range(n), key=lambda k: values[0][k])
        peak = {
            "x": round(x(i), 1), "y": round(y(values[0][i]), 1),
            "label": f"Peak {format_value(values[0][i], unit)}",
            "anchor": "end" if i > n * 0.75 else ("start" if i < n * 0.25 else "middle"),
        }

    table = [{"week": labels[i], "values": [format_value(line[i], unit) for line in values]}
             for i in range(n)]

    return {
        "title": title, "width": width, "height": HEIGHT,
        "left": LEFT, "right": width - RIGHT, "baseline": round(y(0), 1),
        "grid": grid, "xlabels": xlabels, "series": out_series, "peak": peak,
        "table": table, "empty": not any(v for line in values for v in line),
        "summary_label": "final" if summary == "last" else "total",
        "partial": partial if not cumulative else [],
    }
