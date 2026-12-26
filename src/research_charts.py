"""Publication and projection figures for the research edition."""

from math import log10

import numpy as np

from src.analysis import BASE, TARGET_X, TARGET_Z, imaging
from src.plotting import Figure, MUTED, NAVY, RED, TEAL, error_plot, image_plot, ray_plot, ticks
from src.research import ThermalLayer


BLUE = "#4B7799"
SAND = "#C89A63"
PALE = "#EDF0ED"
COLORS = (NAVY, TEAL, RED, BLUE)


def logticks(values):
    return [(log10(v), f"{v:g}") for v in values]


def profiles(slide, data, previous):
    figure = Figure(slide)
    for i, label in enumerate(("同溫差與地面梯度", "近地折射率梯度")):
        y_range, y_ticks, y_label = (
            ((29, 51), ticks((30, 35, 40, 45, 50)), "氣溫 (°C)") if i == 0
            else ((0, 800), ticks(range(0, 801, 200)), "dn/dz × 10^6 (1/m)")
        )
        xy = figure.axes(i, label, (0, 15), y_range, ticks(range(0, 16, 3)), y_ticks, "離地高度 (cm)", y_label)
        for shape, color in zip(("exponential", "rational"), COLORS):
            layer = ThermalLayer(shape)
            z = np.linspace(0, 0.15, 501)
            value = layer.ambient + layer.delta * layer.excess_shape(z) - 273.15 if i == 0 else layer.optics(z)[1] * 1e6
            figure.line(xy, zip(z * 100, value), color)
        if i == 0:
            figure.legend(i, (("指數", NAVY), ("有理式", TEAL)))
    return figure


def visibility(slide, data, previous):
    row_colors = {0: "#ADB7AE", 1: "#76A2B9", 2: SAND, 3: "#399590"}
    figure = Figure(slide)
    for i, eye in enumerate((0.50, 1.50)):
        xy = figure.axes(i, f"眼高 {eye:.2f} m", (55, 655), (0.0375, 1.5125),
                         ticks(range(100, 651, 100)), ticks((0.25, 0.5, 0.75, 1, 1.25, 1.5)), "物距 (m)", "物高 (m)")
        for h, x, z, up, down, _ in data["visibility"][1]:
            if h != eye:
                continue
            code = bool(up) + 2 * bool(down)
            left, top = xy(x - 5, z + 0.0125)
            right, bottom = xy(x + 5, z - 0.0125)
            figure.draw.rectangle((left, top, right, bottom), fill=row_colors[code])
        figure.line(xy, [(55, 0.0375), (655, 0.0375)], MUTED)
        figure.line(xy, [(55, 0.0375), (55, 1.5125)], MUTED)
        if i == 0:
            figure.line(xy, [(TARGET_X, TARGET_Z)], RED, marks=True)
    figure.legend(0, (("無像", "#ADB7AE"), ("正像", "#76A2B9"), ("倒像", SAND), ("雙像", "#399590")))
    return figure


def fold_plot(slide, data, previous):
    figure = Figure(slide)
    xy = figure.axes(0, "射線在物平面的高度", (-0.35, 0.16), (0, 1.05),
                     ticks((-0.3, -0.2, -0.1, 0, 0.1)), ticks((0, .25, .5, .75, 1)), "觀測仰角 (°)", "物高 (m)")
    for distance, color in zip((100, 160, 280, 450), COLORS):
        runs = []
        for x, a, z in data["angular_slices"][1]:
            if x != distance:
                continue
            if z is not None and -0.35 <= a <= 0.16 and 0 <= z <= 1.05:
                if not runs:
                    runs.append([])
                runs[-1].append((a, z))
            elif runs and runs[-1]:
                runs.append([])
        for run in runs:
            figure.line(xy, run, color)
    figure.legend(0, tuple((f"{x} m", c) for x, c in zip((100, 160, 280, 450), COLORS)))
    xy = figure.axes(1, "折疊位置隨物距改變", (55, 655), (-0.004, 0.15), ticks(range(100, 651, 100)),
                     ticks((0, 0.05, 0.1, 0.15)), "物距 (m)", "折疊物高 (m)")
    for eye, color in zip((0.25, 0.5, 1, 1.5), COLORS):
        xy_rows = [(x, z) for h, x, _, z in data["fold"][1] if h == eye and z is not None and z <= 0.15]
        figure.line(xy, xy_rows, color)
    figure.legend(1, tuple((f"{h:g} m", c) for h, c in zip((0.25, 0.5, 1, 1.5), COLORS)))
    return figure


def inverse_plot(slide, data, previous):
    figure = Figure(slide)
    x_range = log10(0.0055), log10(0.39)
    xlabels = logticks((0.006, 0.02, 0.06, 0.2))
    for panel, (column, label, ylim, yl, yt) in enumerate((
        (2, "同近緣的溫差解族", (19.2, 35.5), "地面溫差 (K)", (20, 25, 30, 35)),
        (5, "用雙像間隔分辨剖面", (0.245, 0.352), "雙像角距 (°)", (0.25, 0.275, 0.30, 0.325, 0.35)),
    )):
        xy = figure.axes(panel, label, x_range, ylim, xlabels, ticks(yt), "熱層尺度 H (m，對數軸)", yl)
        for shape, color in zip(("exponential", "rational"), COLORS):
            rows = [(log10(r[1]), r[column]) for r in data["inverse"][1]
                    if r[0] == shape and r[column] is not None and ylim[0] <= r[column] <= ylim[1]]
            figure.line(xy, rows, color)
        if panel == 0:
            figure.legend(0, (("指數", NAVY), ("有理式", TEAL)))
    return figure


def distances_plot(slide, data, previous):
    figure = Figure(slide)
    xy = figure.axes(0, "球面可行距離的幾何上限", (log10(.19), log10(22)), (log10(.85), log10(19)),
                     logticks((.2, .5, 1, 2, 5, 10, 20)), logticks((1, 2, 5, 10, 15)), "眼高 (m，對數軸)", "地平線弧長 (km)")
    rows = [r for r in data["spherical_grid"][1] if r[0] == 100 and r[2] == 0.02]
    figure.line(xy, [(log10(r[1]), log10(r[3] / 1000)) for r in rows], NAVY, marks=True)
    figure.dashed(xy, (log10(.19), 1), (log10(22), 1), RED)
    figure.legend(0, (("幾何地平線", NAVY), ("10 km 目標", RED)))
    xy = figure.axes(1, "有解時的 5 mm 轉向溫差", (log10(.19), log10(22)), (log10(.004), log10(75)),
                     logticks((.2, .5, 1, 2, 5, 10, 20)), logticks((.01, .1, 1, 10)), "眼高 (m，對數軸)", "地面溫差 (K，對數軸)")
    for d, c in zip((100, 1000, 10000), COLORS):
        rows = [(log10(r[1]), log10(r[5])) for r in data["spherical_grid"][1]
                if r[0] == d and r[2] == .02 and r[5] is not None and r[5] >= .004]
        figure.line(xy, rows, c, marks=True)
    figure.legend(1, (("100 m", NAVY), ("1 km", TEAL), ("10 km", RED)))
    return figure


def risk_summary(data):
    rows = data["layer_risk"][1]
    result = []
    for method in ("midpoint_n", "linear_n2"):
        for layers in (10, 20, 40, 80, 160, 320, 640, 1280):
            group = [r for r in rows if r[0] == method and r[1] == layers]
            errors = [abs(r[10]) for r in group if r[10] is not None]
            result.append((method, layers, sum(r[4] == "missed_turn" for r in group),
                           sum(r[4] == "false_turn" for r in group), len(errors),
                           float(np.median(errors)), float(np.percentile(errors, 95))))
    return result


def layer_plot(slide, data, previous):
    figure = Figure(slide)
    summary = risk_summary(data)
    for i, (label, bounds, ys, ylabel) in enumerate((
        ("漏判轉向", (-0.55, 10), ticks((0, 2, 4, 6, 8, 10)), "漏判案例數（共 14 個）"),
        ("成功追跡的轉向距離誤差", (-2.5, 2.6), logticks((.01, .1, 1, 10, 100)), "絕對誤差 P95 (m)"),
    )):
        xy = figure.axes(i, label, (0.85, 3.22), bounds, logticks((10, 40, 160, 640, 1280)), ys,
                         "分層數（對數軸）", ylabel)
        for method, color in (("midpoint_n", NAVY), ("linear_n2", TEAL)):
            rows = [(log10(r[1]), r[2] if i == 0 else log10(r[6])) for r in summary if r[0] == method]
            figure.line(xy, rows, color, marks=True)
    figure.legend(0, (("層中點常值", NAVY), ("層內線性 n²", TEAL)))
    return figure


def field_plot(slide, data, previous):
    figure = Figure(slide)
    xy = figure.axes(0, "海面地平線的俯角", (.3, 1.95), (.25, 1.45), ticks((.4, .8, 1.2, 1.6)),
                     ticks((.4, .6, .8, 1, 1.2, 1.4)), "儀器高度 (m)", "俯角 (mrad)")
    for _, _, _, eye, obs, caustic, geometry, *_ in data["fraser_comparison"][1]:
        figure.line(xy, [(eye, geometry), (eye, obs)], "#AAB9C1")
        figure.line(xy, [(eye, geometry)], NAVY, marks=True)
        figure.line(xy, [(eye, obs)], TEAL, marks=True)
    figure.legend(0, (("幾何地平線", NAVY), ("光學地平線實測", TEAL)))
    xy = figure.axes(1, "兩道可量測角線的間隔", (.5, 9.5), (0, .7), ticks(range(1, 10)),
                     ticks((0, .2, .4, .6)), "公開資料列序", "地平線與折疊角距 (mrad)")
    for i, row in enumerate(data["fraser_comparison"][1], 1):
        figure.line(xy, [(i, 0), (i, row[8])], TEAL)
        figure.line(xy, [(i, row[8])], TEAL, marks=True)
    return figure


def uncertainty_plot(slide, data, previous):
    figure = Figure(slide)
    labels = ("聯合輸入", "眼高", "地面溫差", "熱層尺度", "背景氣溫", "氣壓", "角線讀值")
    xy = figure.axes(0, "近緣的中央 95% 模擬區間", (82, 94), (0.3, 7.7), ticks(range(82, 95, 2)),
                     [(7 - i, label) for i, label in enumerate(labels)], "表觀近緣 (m)", "",
                     margin=221 if slide else 167)
    figure.dashed(xy, (ThermalLayer().edge(.5), 0.5), (ThermalLayer().edge(.5), 7.5), MUTED)
    for i, (_, lo, median, hi, _) in enumerate(data["input_budget"][1]):
        figure.line(xy, [(lo, 7 - i), (hi, 7 - i)], TEAL, marks=False)
        figure.line(xy, [(median, 7 - i)], NAVY, marks=True)
        if hi - lo < 1e-3:
            figure.text(xy(median + 0.35, 7 - i), "寬度 < 0.001 m", anchor="lm", color=MUTED)
    counts, bins = np.histogram([row[-1] for row in data["input_draws"][1]], bins=np.arange(80, 98.01, 1))
    upper = int(np.ceil(max(counts) / 500) * 500)
    xy = figure.axes(1, "聯合輸入的近緣分布", (79.4, 98.5), (0, upper), ticks((80, 84, 88, 92, 96)),
                     ticks(range(0, upper + 1, 500)), "表觀近緣 (m)", "模擬次數")
    for left, right, count in zip(bins, bins[1:], counts):
        if count == 0:
            continue
        x0, y0 = xy(left, count)
        x1, y1 = xy(right, 0)
        figure.draw.rectangle((x0 + 2, y0, x1 - 2, y1), fill=TEAL)
    return figure


def build_charts(folder, data, previous):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "slides").mkdir(exist_ok=True)
    mapping, images = imaging()
    builders = {
        "01_profiles": profiles,
        "02_rays": lambda s, d, p: ray_plot(s),
        "03_two_images": lambda s, d, p: image_plot(s, mapping, images),
        "04_visibility": visibility,
        "05_fold": fold_plot,
        "06_inverse": inverse_plot,
        "07_distance": distances_plot,
        "08_layer_risk": layer_plot,
        "09_layer_reference": lambda s, d, p: error_plot(s, p[1]),
        "10_field": field_plot,
        "11_uncertainty": uncertainty_plot,
    }
    for name, render in builders.items():
        for slide in (False, True):
            target = folder / "slides" if slide else folder
            render(slide, data, previous).image.save(target / f"{name}.png", dpi=(300, 300))
