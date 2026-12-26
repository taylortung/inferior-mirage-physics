"""Editable research presentation with data-driven metrics and one argument per slide."""

from collections import Counter
from math import degrees, floor, log10, radians, tan

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

from src.analysis import BASE, EYE, imaging, trajectory
from src.physics_core import bisect
from src.plotting import MUTED, NAVY, PAPER, TEAL
from src.research import ThermalLayer
from src.research_charts import risk_summary


SURFACE = "#EEF3F3"
HEADER_BG = "#E4ECEB"
BORDER = "#CDD9D8"


def _add_run(paragraph, text, size, color, *, bold=False, script=None):
    run = paragraph.add_run()
    run.text = text
    run.font.name = "Microsoft JhengHei"
    run.font.size = Pt(round(size * 0.65) if script else size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color[1:])
    rpr = run._r.get_or_add_rPr()
    if script == "sup":
        rpr.set("baseline", "30000")
    elif script == "sub":
        rpr.set("baseline", "-18000")
    ea = OxmlElement("a:ea")
    ea.set("typeface", "Microsoft JhengHei")
    rpr.append(ea)
    return run


def _sci_segments(value, digits=2):
    exp = floor(log10(abs(value)))
    mantissa = value / (10 ** exp)
    return [(f"{mantissa:.{digits}f}×10", None), (str(exp), "sup")]


def _metrics(data, baseline):
    edge = ThermalLayer().edge(EYE)
    crit_deg = degrees(BASE.critical_angle(EYE))
    _, images = imaging()
    direct, inverted = images
    ref_sep = (-direct[3]) - (-inverted[3])
    inv_near = EYE / tan(radians(inverted[3]))

    vis_rows = data["visibility"][1]
    both_05 = sum(1 for r in vis_rows if r[0] == 0.5 and r[3] > 0 and r[4] > 0)
    both_15 = sum(1 for r in vis_rows if r[0] == 1.5 and r[3] > 0 and r[4] > 0)

    fold_map = {(r[0], r[1]): r[3] for r in data["fold"][1]}
    fold_100 = fold_map[(0.5, 100)] * 1000
    fold_650 = fold_map[(0.5, 650)] * 1000

    inverse = data["inverse"][1]
    paired = [r for r in inverse if r[5] is not None]
    matched = [r for r in paired if abs(r[5] - ref_sep) <= 0.01]

    risk = risk_summary(data)
    mid_10, mid_1280, lin_1280 = risk[0], risk[7], risk[15]
    p95_ratio = round(mid_1280[6] / lin_1280[6])

    field = data["fraser_comparison"][1]
    field_min = min(r[7] for r in field)
    field_max = max(r[7] for r in field)

    budget = data["input_budget"][1]
    joint_lo, joint_hi = budget[0][1], budget[0][3]

    dist_rows, conv_rows, _, _ = baseline
    ref_turn_x = conv_rows[-1][8]
    rk_turn_x = bisect(
        lambda x: trajectory(BASE, 0.28, distance=x, step=0.25)[-1][2],
        ref_turn_x - 1, ref_turn_x + 1,
    )
    rk_turn_diff = abs(rk_turn_x - ref_turn_x)

    sph_5mm = {(r[1], r[2]): r[6] for r in dist_rows if r[0] == "sphere" and r[3] == 0.005}
    return {
        "edge": edge,
        "crit_deg": crit_deg,
        "ref_sep": ref_sep,
        "inv_turn_mm": inverted[5] * 1000,
        "inv_near": inv_near,
        "vis_total": len(vis_rows),
        "both_05": both_05,
        "both_15": both_15,
        "fold_100": fold_100,
        "fold_650": fold_650,
        "inv_total": len(inverse),
        "pairs": len(paired),
        "single": len(inverse) - len(paired),
        "matched": len(matched),
        "mid10_miss": mid_10[2],
        "mid1280_p95": mid_1280[6],
        "lin1280_p95_mm": lin_1280[6] * 1000,
        "p95_ratio": p95_ratio,
        "field_min": field_min,
        "field_max": field_max,
        "joint_lo": joint_lo,
        "joint_hi": joint_hi,
        "draws": len(data["input_draws"][1]),
        "rk_turn_diff": rk_turn_diff,
        "sph_100": sph_5mm[(100, 0.5)],
        "sph_1000": sph_5mm[(1000, 0.5)],
        "sph_10000_20": sph_5mm[(10000, 20.0)],
    }


def write_slides(output, charts, data, baseline):
    m = _metrics(data, baseline)
    ppt = Presentation()
    ppt.slide_width = 12_192_000
    ppt.slide_height = 6_858_000
    total = 14

    def textbox(slide, text, left, top, width, height, size, color=NAVY, *, bold=False, name="Text"):
        shape = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
        shape.name = name
        tf = shape.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for i, line in enumerate(text.splitlines()):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(8)
            _add_run(p, line, size, color, bold=bold)
        return shape

    def rich_textbox(slide, lines, left, top, width, height, size, color=NAVY, *, bold=False, name="Text"):
        shape = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
        shape.name = name
        tf = shape.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for i, segments in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(8)
            for seg_text, script in segments:
                _add_run(p, seg_text, size, color, bold=bold, script=script)
        return shape

    def card(slide, left, top, width, height, fill_hex=SURFACE, border_hex=BORDER):
        box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
        box.adjustments[0] = 0.08
        box.fill.solid()
        box.fill.fore_color.rgb = RGBColor.from_string(fill_hex[1:])
        if border_hex:
            box.line.color.rgb = RGBColor.from_string(border_hex[1:])
            box.line.width = Pt(1.0)
        else:
            box.line.fill.background()
        return box

    def slide(title, subtitle, notes):
        page = ppt.slides.add_slide(ppt.slide_layouts[6])
        fill = page.background.fill
        fill.solid()
        fill.fore_color.rgb = RGBColor.from_string(PAPER[1:])
        page.notes_slide.notes_text_frame.text = notes
        if title:
            textbox(page, title, .65, .44, 12.00, .64, 34, bold=True, name="Title")
            textbox(page, subtitle, .69, 1.18, 11.96, .42, 19, MUTED, name="Subtitle")
            textbox(page, f"{len(ppt.slides):02} / {total}", 11.93, 7.08, .82, .24, 12, MUTED)
        return page

    def chart(title, subtitle, figure_name, takeaway, notes):
        page = slide(title, subtitle, notes)
        width = 11.35
        page.shapes.add_picture(
            str(charts / "slides" / f"{figure_name}.png"),
            Inches((13.333333 - width) / 2), Inches(1.70), width=Inches(width),
        )
        textbox(page, takeaway, .71, 6.56, 11.95, .42, 19)

    # Slide 1: Cover
    cover = slide("", "", "開場約 20 秒。同樣看起來像積水的兩段路，遠方景物的倒像可以不一樣。")
    textbox(cover, "普通物理期末專題研究報告", .83, .95, 11.6, .45, 20, TEAL, bold=True)
    textbox(cover, "熱路面下現海市蜃樓", .78, 1.88, 12.0, 1.05, 54, bold=True, name="Title")
    rule = cover.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(.82), Inches(3.12), Inches(11.65), Inches(.04))
    rule.fill.solid()
    rule.fill.fore_color.rgb = RGBColor.from_string(TEAL[1:])
    rule.line.fill.background()
    textbox(cover, "成像、熱層反推與模型誤差", .82, 3.44, 11.1, .74, 30, name="Subtitle")
    textbox(cover, "研究版 v2.01　｜　2026 年 12 月 26 日", .84, 5.84, 9.0, .42, 18, MUTED)

    # Slide 2: Three distances + geometric equations
    s2 = slide(
        "先把三個距離分開",
        "反向光線由相機出發，沿水平朝遠景追跡",
        "30 秒。這三個距離不能直接互換。100 m、1 km、10 km 的作業題採第三個口徑。",
    )
    for i, (lead, detail) in enumerate((
        ("物距 x_s", "指定景物在遠處的實際水平位置"),
        ("轉向距離 x_t", "折射光路到達最低點（α = 0）的水平位置"),
        ("表觀交點 D", "初始視線直線延長後與路面的第一交點"),
    )):
        top = 1.92 + i * 1.02
        if "_" in lead:
            sym_base, sym_sub = lead.split("_")
            rich_textbox(s2, [[(sym_base, None), (sym_sub, "sub")]], .86, top, 2.8, .56, 25, TEAL, bold=True)
        else:
            textbox(s2, lead, .86, top, 2.8, .56, 25, TEAL, bold=True)
        textbox(s2, detail, 3.85, top + .04, 8.8, .56, 22)
    card(s2, .80, 5.20, 11.75, 1.38)
    rich_textbox(
        s2,
        [
            [("平面表觀近緣：", None), ("D", None), ("c", "sub"), (" = h", None), ("e", "sub"), (" / tan β", None), ("c", "sub"), ("（基準 0.5 m 眼高約 ", None), (f"{m['edge']:.1f} m）", None)],
            [("球面第一交點幾何上限：", None), ("D 最大可達 R arccos[R / (R + h", None), ("e", "sub"), (")]（0.5 m 眼高約 2.52 km）", None)],
        ],
        1.10, 5.44, 11.2, .98, 20, NAVY,
    )

    # Slides 3-12: Charts with data-driven takeaways
    chart("兩種熱層在地面有相同梯度", "背景 30 °C，地面氣溫高 20 K，尺度均為 2 cm", "01_profiles",
          "有理式尾端衰減較慢，提供檢驗剖面形式的對照。",
          "30 秒。指數式源自道路文獻，有理式按同樣的地面梯度構造。https://siebrenvanderwerf.nl/docs/2011_AsphaltMirage_AO.pdf")
    chart("俯角和溫差共同決定轉向", "平面射線的轉向條件為 n(z) = q", "02_rays",
          f"基準臨界俯角 {m['crit_deg']:.3f}°，表觀近緣 {m['edge']:.1f} m。",
          "40 秒。固定溫差改俯角，再固定角度改溫差，指出兩組觸地射線。")
    chart("同一物點可形成正像和倒像", "物距 280 m，物高 0.65 m，眼高 0.5 m", "03_two_images",
          f"兩像相隔 {m['ref_sep']:.4f}°，分支斜率符號相反。",
          f"45 秒。先看左圖路徑，再看右圖兩個交點。倒像的轉向高度 {m['inv_turn_mm']:.2f} mm，表觀交點約 {m['inv_near']:.1f} m。")
    chart("眼高改變可見與雙像區域", f"四眼高、60 個物距、59 個物高，共 {m['vis_total']:,} 格", "04_visibility",
          f"這一格網中，眼高 0.5 m 有 {m['both_05']:,} 格雙像，1.5 m 有 {m['both_15']:,} 格。",
          "40 秒。只有正像、無像與雙像分區由角映射的根數與斜率決定。統計格網由研究設定。")
    chart("兩道像角在折疊邊界合併", "求物高對觀測仰角映射的局部極小值", "05_fold",
          f"眼高 0.5 m 時，折疊物高從 100 m 的 {m['fold_100']:.2f} mm 升至 650 m 的 {m['fold_650']:.2f} mm。",
          "35 秒。談物高與角度映射。光束幾何可定位焦散，亮度需考慮實際相機光圈和湍流。")
    chart("相同近緣可以給出不同成像", f"兩種剖面各 34 組尺度，皆配對到近緣 {m['edge']:.1f} m", "06_inverse",
          f"再用雙像角距約束，容許誤差 ±0.01°，{m['inv_total']} 組縮至 {m['matched']} 組。",
          f"50 秒。左圖是一項觀測對應一族解。右圖用雙像角距另作預測，{m['pairs']} 組有雙像、{m['single']} 組只剩正像。使用 {m['ref_sep']:.4f}° 的角距與 ±0.01° 容許誤差後剩 {m['matched']} 組。")
    chart("10 km 的表觀交點受眼高限制", "球面靜力乾空氣，轉向高度固定 5 mm", "07_distance",
          "眼高 0.5 m 的幾何地平線為 2.52 km；10 km 的切線眼高約 7.85 m。",
          f"40 秒。20 m 眼高案例約需 {m['sph_10000_20']:.2f} K 地面溫差。100 m 與 1 km 在 0.5 m 高度的值為 {m['sph_100']:.2f} K、{m['sph_1000']:.4f} K。")
    chart("粗分層會漏掉應該轉向的射線", "兩方法、八個層數，另設兩條觸地對照", "08_layer_risk",
          f"10 層的常值法漏判 {m['mid10_miss']}/14；最細網格的 P95 由 {m['mid1280_p95']:.2f} m 降至 {m['lin1280_p95_mm']:.2f} mm。",
          "40 秒。漏判與成功追跡時的距離誤差各自呈報。1280 層時兩法分母皆為十四。")
    chart("海面角資料提供外部量級", "Fraser 表 I 的九個公開經緯儀觀測", "10_field",
          f"光學地平線俯角較無大氣球面值多 {m['field_min']:.3f}–{m['field_max']:.3f} mrad。",
          "35 秒。角讀值和同眼高的幾何值比較；海面資料用於角度尺度。https://doi.org/10.1364/AO.18.001724")
    chart("基準近緣對地面溫差最敏感", f"固定種子 20261224，共 {m['draws']:,} 組輸入擾動", "11_uncertainty",
          f"所設輸入範圍內，近緣中央 95% 模擬區間為 {m['joint_lo']:.2f}–{m['joint_hi']:.2f} m。",
          "40 秒。五項擾動分布為獨立均勻；角線讀值另跑。近緣對薄層尺度局部不敏感，成像卻會受影響。")

    # Slide 13: Quantified error budget table
    s13 = slide(
        "三層誤差放在同一張預算表",
        "數值誤差已收斂至毫米以下，實地預測由輸入與模型主導",
        "35 秒。可交棒給實測設計主講者。讓不同日期或高度保留做外部檢驗。",
    )
    budget_rows = [
        ("誤差層級", [("代表量級", None)], "判讀與驗收意義"),
        ("數值積分", _sci_segments(m["rk_turn_diff"], 2) + [(" m", None)], "RK4 與連續積分對照，拋物線測試達 4 階收斂"),
        ("數值分層", [(f"{m['mid1280_p95']:.2f} m → {m['lin1280_p95_mm']:.2f} mm", None)], f"1280 層線性法降 {m['p95_ratio']} 倍；10 層 0 漏判"),
        ("輸入量測", [(f"{m['joint_lo']:.2f}–{m['joint_hi']:.2f} m", None)], "12,000 次擾動 95% 模擬區間，地面溫差最敏感"),
        ("模型與幾何", [("10 km 落差 7.85 m", None)], "剖面尾端、曲率、路形起伏與遮蔽須外場同步量測"),
    ]
    tbl = s13.shapes.add_table(len(budget_rows), 3, Inches(.70), Inches(1.88), Inches(11.95), Inches(4.05)).table
    for col, w in zip(tbl.columns, (2.15, 3.25, 6.55)):
        col.width = Inches(w)
    for ridx, (tier, metric_segs, note) in enumerate(budget_rows):
        bg = HEADER_BG if ridx == 0 else (PAPER if ridx % 2 == 1 else SURFACE)
        for cidx, content in enumerate(([(tier, None)], metric_segs, [(note, None)])):
            cell = tbl.cell(ridx, cidx)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(.14)
            cell.margin_right = Inches(.12)
            cell.margin_top = Inches(.08)
            cell.margin_bottom = Inches(.08)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor.from_string(bg[1:])
            p = cell.text_frame.paragraphs[0]
            txt_color = TEAL if (ridx > 0 and cidx == 1) else NAVY
            is_bold = (ridx == 0) or (cidx in (0, 1))
            for seg_text, script in content:
                _add_run(p, seg_text, 19 if ridx == 0 else 18, txt_color, bold=is_bold, script=script)
    textbox(s13, "實測驗證設計：2 種相機高度 × 2 處物距 × 同步多高度遮輻射測溫，跨日留出檢驗。", .72, 6.26, 11.9, .46, 18, MUTED)

    # Slide 14: Conclusions with Hero KPI badges
    s14 = slide(
        "近緣定得住，熱層仍有多解",
        "用第二個觀測量區分剖面，並先檢查眼高與曲率",
        "25 秒。回答研究問題並回扣開場。備查：解析特例、量測表、遠距反推、數值誤差皆見書面報告。",
    )
    conclusions = (
        (f"{m['inv_total']} → {m['matched']} 組", "成像與反推", f"同近緣剖面可呈現單像或雙像，加入雙像角距（±0.01°）仍須第二物距或眼高分辨。"),
        ("2.52 km 上限", "遠距與曲率", "眼高 0.5 m 的幾何地平線僅 2.52 km；10 km 第一路面交點至少需約 7.85 m 眼高。"),
        (f"P95 降 {m['p95_ratio']} 倍", "數值與分層", f"層內線性 n² 消除粗層漏判，1280 層誤差由 {m['mid1280_p95']:.2f} m 降至 {m['lin1280_p95_mm']:.2f} mm。"),
    )
    for i, (kpi, lead, detail) in enumerate(conclusions):
        top = 1.92 + i * 1.48
        card(s14, .75, top, 2.75, 1.18, HEADER_BG, BORDER)
        textbox(s14, kpi, .88, top + .18, 2.48, .50, 26, TEAL, bold=True)
        textbox(s14, lead, .90, top + .72, 2.45, .36, 16, MUTED, bold=True)
        textbox(s14, detail, 3.82, top + .22, 8.80, .86, 21, NAVY)

    assert len(ppt.slides) == total
    ppt.save(output)
