"""Render independently sized 300 DPI plots with Pillow."""

import os
from math import log10, radians, tan
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.analysis import BASE, EYE, TARGET_X, TARGET_Z, trajectory
from src.physics_core import Profile


NAVY = "#1B2A4A"
TEAL = "#117571"
RED = "#B83232"
MUTED = "#4F5D70"
GRID = "#D5DCDF"
PAPER = "#FAF7F2"


def font_path(bold=False):
    directory = Path(os.environ.get("MIRAGE_FONT_DIR", "C:/Windows/Fonts"))
    return str(directory / ("msjhbd.ttc" if bold else "msjh.ttc"))


class Figure:
    def __init__(self, slide, panels=2):
        self.slide = slide
        self.width = (2070 if panels == 2 else 1320) if slide else (1550 if panels == 2 else 1140)
        self.height = 860 if slide else 650
        self.image = Image.new("RGB", (self.width, self.height), PAPER if slide else "white")
        self.draw = ImageDraw.Draw(self.image)
        self.regular = ImageFont.truetype(font_path(), 38 if slide else 29)
        self.bold = ImageFont.truetype(font_path(True), 44 if slide else 34)
        self.panel_width = self.width / panels

    def text(self, xy, label, *, anchor="mm", color=NAVY, bold=False):
        self.draw.text(xy, label, fill=color, font=self.bold if bold else self.regular, anchor=anchor)

    def axes(self, panel, title, x_range, y_range, x_ticks, y_ticks, xlabel, ylabel, *, margin=None):
        if margin is None:
            margin = 118 if self.slide else 90
        x0 = margin + panel * self.panel_width
        x1 = (panel + 1) * self.panel_width - 46
        y0 = 142 if self.slide else 114
        y1 = self.height - (196 if self.slide else 150)

        def xy(x, y):
            return (
                x0 + (x - x_range[0]) * (x1 - x0) / (x_range[1] - x_range[0]),
                y1 - (y - y_range[0]) * (y1 - y0) / (y_range[1] - y_range[0]),
            )

        self.text((x0, 22 if self.slide else 20), title, anchor="lt", bold=True)
        self.text((x0, y0 - (18 if self.slide else 16)), ylabel, anchor="lb", color=MUTED)
        for y, label in y_ticks:
            _, yp = xy(0, y)
            self.draw.line((x0, yp, x1, yp), fill=GRID, width=2)
            self.text((x0 - (14 if self.slide else 12), yp), label, anchor="rm", color=MUTED)
        for x, label in x_ticks:
            xp, _ = xy(x, 0)
            self.draw.line((xp, y1, xp, y1 + 8), fill=MUTED, width=2)
            self.text((xp, y1 + (14 if self.slide else 12)), label, anchor="mt", color=MUTED)
        self.draw.line((x0, y0, x0, y1, x1, y1), fill=MUTED, width=3)
        self.text(((x0 + x1) / 2, y1 + (86 if self.slide else 68)), xlabel, color=MUTED)
        return xy

    def line(self, xy, data, color, *, marks=False):
        points = [xy(*point) for point in data]
        if len(points) >= 2:
            self.draw.line(points, fill=color, width=7 if self.slide else 5, joint="curve")
        if marks:
            radius = 9 if self.slide else 7
            for x, y in points:
                self.draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)

    def dashed(self, xy, start, end, color):
        for j in range(0, 40, 2):
            points = [
                xy(*(a + (b - a) * k / 40 for a, b in zip(start, end)))
                for k in (j, j + 1)
            ]
            self.draw.line(points, fill=color, width=4)

    def legend(self, panel, entries):
        x = panel * self.panel_width + (118 if self.slide else 90)
        y = self.height - (42 if self.slide else 30)
        for label, color in entries:
            self.draw.line((x, y, x + 25, y), fill=color, width=6)
            self.text((x + 34, y), label, anchor="lm")
            x += self.draw.textlength(label, font=self.regular) + 62


def ticks(values):
    return [(value, f"{value:g}") for value in values]


def profile_plot(slide):
    figure = Figure(slide)
    heights = [i / 4000 for i in range(401)]
    for panel, (title, function, bounds, yticks, unit) in enumerate((
        ("近地空氣溫度", lambda z: BASE.temperature(z) - 273.15, (29, 51), (30, 35, 40, 45, 50), "溫度 (°C)"),
        ("空氣折射率", lambda z: BASE.refractivity(z) * 1e6, (244, 265), (245, 250, 255, 260, 265), "(n - 1) × 10^6"),
    )):
        xy = figure.axes(panel, title, (0, 10), bounds, ticks(range(0, 11, 2)), ticks(yticks), "離地高度 (cm)", unit)
        figure.line(xy, [(z * 100, function(z)) for z in heights], (RED, TEAL)[panel])
    return figure


def ray_plot(slide):
    figure = Figure(slide)
    variants = (
        ("改變入射俯角", [(BASE, a) for a in (0.18, 0.28, 0.38)], ("0.18°", "0.28°", "0.38°")),
        ("改變地面溫差（近轉向處）", [(Profile(t), 0.28) for t in (10, 20, 30)], ("10 K", "20 K", "30 K")),
    )
    colors = (NAVY, TEAL, RED)
    for panel, (title, cases, labels) in enumerate(variants):
        start, end = (0, 200) if panel == 0 else (90, 130)
        y_bounds = (0, 0.65) if panel == 0 else (0, 0.13)
        step = 50 if panel == 0 else 10
        heights = (0, 0.2, 0.4, 0.6) if panel == 0 else (0, 0.03, 0.06, 0.09, 0.12)
        xy = figure.axes(panel, title, (start, end), y_bounds, ticks(range(start, end + 1, step)),
                         ticks(heights), "水平距離 (m)", "離地高度 (m)")
        for (profile, angle), color in zip(cases, colors):
            points = trajectory(profile, angle, distance=end)
            figure.line(xy, [(x, max(0, z)) for x, z, _ in points if x >= start], color)
        figure.legend(panel, zip(labels, colors))
    return figure


def image_plot(slide, mapping, images):
    figure = Figure(slide)
    xy = figure.axes(0, "同一物點的兩條光路", (0, 280), (0, 0.8), ticks(range(0, 281, 70)),
                     ticks((0, 0.2, 0.4, 0.6, 0.8)), "水平距離 (m)", "離地高度 (m)")
    for row, color in zip(images, (NAVY, TEAL)):
        points = trajectory(BASE, row[3], distance=TARGET_X, step=0.125)
        figure.line(xy, [(x, z) for x, z, _ in points], color)
    d = EYE / tan(radians(images[1][3]))
    figure.dashed(xy, (0, EYE), (d, 0), RED)
    figure.legend(0, (("直達", NAVY), ("轉向", TEAL), ("視線延長", RED)))
    xy = figure.axes(1, "物高與視角的局部斜率", (-0.35, 0.15), (0, 1.05),
                     ticks((-0.3, -0.2, -0.1, 0, 0.1)), ticks((0, 0.25, 0.5, 0.75, 1)),
                     "觀測仰角 (°)", "物點高度 (m)")
    # Split where rays hit the ground or exceed the visible plotting region.
    pieces = []
    for angle, z, _ in reversed(mapping):
        elevation = -angle
        if not -0.35 <= elevation <= 0.15 or not 0 <= z <= 1.05:
            if pieces and pieces[-1]:
                pieces.append([])
            continue
        if not pieces:
            pieces.append([])
        if pieces[-1] and elevation - pieces[-1][-1][0] > 0.001001:
            pieces.append([])
        pieces[-1].append((elevation, z))
    for piece in pieces:
        figure.line(xy, piece, NAVY)
    figure.dashed(xy, (-0.35, TARGET_Z), (0.15, TARGET_Z), MUTED)
    for row, color in zip(images, (NAVY, TEAL)):
        figure.line(xy, [(-row[3], TARGET_Z)], color, marks=True)
    return figure


def error_plot(slide, convergence):
    figure = Figure(slide)
    for panel, (title, column, limits, yticks, unit) in enumerate((
        ("轉向高度誤差", 5, (-7, -1.5), range(-7, -1), "log10 |Δz|（m）"),
        ("轉向距離誤差", 6, (-4, 1), range(-4, 2), "log10 |Δx|（m）"),
    )):
        xy = figure.axes(panel, title, (-3.45, -1.25), limits,
                         ticks((-3.4, -3, -2.5, -2, -1.5)), ticks(yticks), "log10 層厚（m）", unit)
        for method, color in (("midpoint_n", NAVY), ("linear_n2", TEAL)):
            rows = [r for r in convergence if r[0] == method and r[column] is not None]
            figure.line(xy, [(log10(r[2]), log10(r[column])) for r in rows], color, marks=True)
        if panel == 0:
            figure.legend(panel, (("層中點常值", NAVY), ("層內線性 n²", TEAL)))
    return figure


def render_figures(root, mapping, images, convergence):
    outputs = (
        ("fig1_profile.png", "chart_p03.png", profile_plot),
        ("fig2_rays.png", "chart_p04.png", ray_plot),
        ("fig3_images.png", "chart_p05.png", lambda slide: image_plot(slide, mapping, images)),
        ("fig4_error.png", "chart_p07.png", lambda slide: error_plot(slide, convergence)),
    )
    figures = root / "figures"
    (figures / "slides").mkdir(parents=True, exist_ok=True)
    for report, slide, builder in outputs:
        builder(False).image.save(figures / report, dpi=(300, 300))
        builder(True).image.save(figures / "slides" / slide, dpi=(300, 300))
