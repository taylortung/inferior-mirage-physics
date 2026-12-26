"""Generate the written report and editable classroom slides from the results."""

from math import degrees, radians, tan
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.analysis import BASE, EYE
from src.plotting import GRID, MUTED, NAVY, PAPER, RED, TEAL, font_path


PAPER_URL = "https://siebrenvanderwerf.nl/docs/2011_AsphaltMirage_AO.pdf"
NIST_URL = "https://emtoolbox.nist.gov/wavelength/documentation.asp"
EARTH_URL = "https://nssdc.gsfc.nasa.gov/planetary/factsheet/sunfact.html"
AIR_URL = "https://www.grc.nasa.gov/www/k-12/airplane/atmosmet.html"
ALT_URL = "https://doi.org/10.1007/s11434-011-4347-9"
DATE = "20261226"


def table_distance(distances):
    rows = [("路面", "表觀距離", "眼高", "俯角", "擦地 ΔT", "5 mm ΔT", "5 mm 轉向距離")]
    for limit, case in zip(distances[::2], distances[1::2]):
        geometry, d, eye, _, _, angle, delta, _, xt, _ = case
        rows.append((
            "平面" if geometry == "flat" else "球面", f"{d:,.0f} m", f"{eye:g} m",
            "—" if angle is None else f"{angle:.5f}°",
            "—" if delta is None else f"{limit[6]:.5g} K",
            "—" if delta is None else f"{delta:.5g} K",
            "超過地平線" if xt is None else f"{xt:,.1f} m",
        ))
    return rows


def report_pages(profiles, distances, images, layers, rk, flat_error):
    beta = BASE.critical_angle(EYE)
    edge = EYE / tan(beta)
    direct, inverse = images
    near = EYE / tan(radians(inverse[3]))
    midpoint, linear = layers[-2:]
    return [
        ("熱路面上的下現海市蜃樓", [
            ("subtitle", "梯度折射率光線追跡、成像條件與分層誤差"),
            ("p", "大學物理期末專題　｜　2026 年 12 月 26 日"),
            ("h", "摘要"),
            ("p", f"本文以公開熱路面研究的參數建立乾空氣折射率剖面，由觀測者反向追跡光線。背景 30 °C、地面空氣高 20 K、熱層尺度 2 cm、眼高 0.5 m 時，基準臨界俯角為 {degrees(beta):.3f}°，表觀近緣為 {edge:.1f} m。距離 280 m、高度 0.65 m 的物點同時形成正像與下方倒像。球面模型中，0.5 m 眼高的幾何地平線約為 2.52 km，10 km 的路面表觀位置需改變觀測條件。最細網格的層內線性法將轉向距離誤差從 {midpoint[6]:.3f} m 降到 {linear[6]*1000:.2f} mm。"),
            ("h", "研究問題"),
            ("p", "一、空氣溫度隨高度如何改變折射率？哪些入射俯角會使光線在觸地前轉向？"),
            ("p", "二、地面溫差、熱層厚度和眼高如何影響近緣？能否由同一物點得到正像和倒像？"),
            ("p", "三、100 m、1 km、10 km 的表觀路面位置各需要什麼條件？曲率如何改變可行範圍？"),
            ("p", "四、垂直分層帶來多少轉向高度、轉向距離誤差？線性插值可改善多少？"),
            ("h", "距離與座標"),
            ("p", "觀測者位於 (0,hₑ)，x 水平朝遠景，z 向上，平面路面為 z = 0。視角 α 從水平線起算，向上為正；俯角 β = −α。本文記錄物點所在的水平距離 xₛ、射線最低點的水平位置 xₜ，以及眼睛沿初始視線延長至路面的表觀距離 D。球面情境則用地表弧長。"),
            ("p", "透明空氣的彎光可把低仰角天空或遠方景物投到路面方向。本文計算射線位置與成像方向，並以公開文獻校準參數量級。"),
        ]),
        ("空氣溫度和折射率剖面", [
            ("p", "van der Werf 的熱路面研究以指數溫度剖面重現公路蜃景，並報告基準剖面設定符合其現場量級。本文把道路設為平坦，並選 30 °C 與標準氣壓作比較基準。風、濕度與路面起伏會改變實際成像。[1,2,5]"),
            ("eq", "T(z) = T∞ + ΔT exp(−z/H)"),
            ("eq", "n(z) = 1 + AP/T(z)，dn/dz = APΔT exp(−z/H) / (HT²)"),
            ("table", [
                ("量", "數值／模型", "依據及適用條件"),
                ("A", "7.872 × 10⁻⁷ K/Pa", "[1] 式 1，乾空氣可見光近似"),
                ("P₀、T∞", "101 325 Pa、303.15 K", "標準氣壓與選定的背景 30 °C"),
                ("ΔT、H、hₑ", "20 K、0.02 m、0.50 m", "[1] 式 5 和圖 3 的模擬設定"),
                ("R、g、Rₐ", "6371 km、9.80665 m/s²、287.05 J/(kg K)", "[3,4] 地球平均半徑、標準重力與乾空氣理想氣體常數"),
            ]),
            ("fig", "fig1_profile.png"),
            ("caption", "圖 1　模型中近地熱空氣的折射率比上層低。橫軸為幾何高度，圖表由上式生成。"),
            ("p", f"基準剖面 z = 0、2、10 cm 的 n 值分別為 {profiles[0][2]:.9f}、{profiles[3][2]:.9f}、{profiles[6][2]:.9f}。對應氣溫為 {profiles[0][1]:.2f}、{profiles[3][1]:.2f}、{profiles[6][1]:.2f} °C。壓力近地一公尺的靜力影響約為每公尺 3 × 10⁻⁸ 的折射率變化，遠小於本基準熱層內的總折射率差。"),
            ("p", "文獻資料流程保留照片估計與模擬設定各 1 筆。照片中的近緣約 160 m，眼高約 1 m，且路面有起伏。[1] 同樣眼高、本文平路基準給出約 175.2 m，只作量級對照。"),
        ]),
        ("俯角、梯度與倒像", [
            ("p", "折射率只依 z 變化時，斯涅耳定律給出水平不變量 q = n(z) cos α。反向追跡的方程式為 dz/dx = tan α 與 dα/dx = (dn/dz)/n。轉向處 α = 0，因此 q = n(zₜ)。"),
            ("eq", "βcrit = arccos[n(0)/n(hₑ)]，Dmin = hₑ / tan βcrit"),
            ("p", "對單調增加的折射率，0 < β < βcrit 時在地面以上轉向。β 等於臨界角時擦地，較陡時觸地。提高 ΔT 會增大此剖面的臨界角。增高眼睛會把近緣推遠，基準下 0.3、0.5、1.5 m 眼高分別約為 52.6、87.6、262.9 m。"),
            ("fig", "fig2_rays.png"),
            ("caption", "圖 2　固定眼高 0.5 m 與熱層尺度 2 cm。左圖固定 ΔT = 20 K，右圖固定俯角 0.28°。線在路面結束代表觸地。"),
            ("fig", "fig3_images.png"),
            ("caption", "圖 3　左圖示同一物點的兩條光路及表觀視線延長。右圖固定物距 280 m，讀取局部物高和觀測仰角關係。"),
            ("p", f"物點高 0.65 m 時，正像仰角 {(-direct[3]):.5f}°，倒像仰角 {(-inverse[3]):.5f}°。物高對仰角的局部斜率分別為 {direct[4]:.2f}、{inverse[4]:.2f} m/°，後者對應垂直倒像。其轉向高度 {inverse[5]*1000:.2f} mm，表觀路面距離 {near:.1f} m。"),
        ]),
        ("100 公尺、1 公里、10 公里的條件", [
            ("p", "固定背景 30 °C、P₀ = 101 325 Pa、H = 0.02 m。平面用 β = arctan(hₑ/D) 指定視線，並解 n(zₜ) = n(hₑ)cos β 求 ΔT。擦地條件 zₜ = 0 給出近緣下限，另以 zₜ = 5 mm 示範地面上方轉向，避免把臨界條件解讀為穩定成像。"),
            ("p", "球面中設 φ = D/R 且 r = R + z，由弦方向計算 tan β = [hₑ + R(1 − cos φ)]/(R sin φ)。地面第一交點要求 D ≤ R arccos[R/(R+hₑ)]。角向對稱給出 q = n(r)r cos α；使用 q/R 解轉向，再積分 dφ/dz 求最低點的弧長位置。"),
            ("eq", "P(z) = P₀ exp[−(g/Rₐ) ∫₀ᶻ dz′/T(z′)]"),
            ("table", table_distance(distances)),
            ("caption", "表 1　ΔT 是模型的地面空氣與背景溫差。擦地欄為極限值。最右欄為光路實際轉向位置，左側距離為視線延長的表觀位置。"),
            ("p", "當熱層遠薄於眼高且俯角、相對溫差都很小時，平面表觀近緣約與 ΔT 的平方根成反比。將近緣從 100 m 推遠到 10 km，固定眼高時需要非常小的溫差，這時曲率與靜力壓差不可忽略。"),
            ("p", "在曲率半徑 6371 km 的球面，0.5 m 眼高的幾何地平線為 2.524 km，10 km 地表點無法成為直線視線的第一交點。10 km 目標至少需要約 7.85 m 眼高才達幾何切線。示例取眼高 20 m，地平線約 15.96 km，5 mm 轉向案例需要約 1.98 K。"),
            ("p", "此反推給定一條可轉向的視線，預測亮度與可辨識的景物仍須指定背景、物高、氣象及曝光。路面有起伏時，曲率半徑和第一交點會改變。"),
        ]),
        ("分層誤差與改善", [
            ("p", "同一眼高 0.50 m、俯角 0.28°、溫差 20 K 掃描 10–1280 層。連續解從 q = n(zₜ) 直接反求 zₜ，再積分 dx/dz = q/√(n² − q²)。代換 z = zₜ + u² 將轉向端的根號奇異性移除，用 8192 格 Simpson 積分；對半改用 4096 格確認距離差小於 10⁻⁸ m。"),
            ("p", f"參考最低點為 zₜ = {linear[7]*1000:.6f} mm、xₜ = {linear[8]:.6f} m。中點常值法逐層使用固定 n，以該起始層 n 確定 q，到達折射率門檻的界面時轉向。層內線性法對 n² 插值，以端點 n 設定初值並在該層內解 n² = q²。"),
            ("eq", "Δx = 2qΔz / [√(n上² − q²) + √(n下² − q²)]"),
            ("fig", "fig4_error.png"),
            ("caption", "圖 4　以連續參考解計算絕對誤差。常值法在 10、20 層漏掉轉向，因此圖中沒有這兩個誤差點。完整結果及失敗案例都保留在 CSV。"),
            ("table", [
                ("1280 層，層厚 0.391 mm", "轉向高度誤差", "轉向距離誤差"),
                ("中點常值 n", f"{midpoint[5]*1000:.5f} mm", f"{midpoint[6]:.5f} m"),
                ("層內線性 n²", f"{linear[5]*1000:.5f} mm", f"{linear[6]:.5f} m"),
            ]),
            ("p", "中點法的轉向被量化到界面，誤差會隨轉向點相對網格的位置波動，且近轉向處的小分母會放大水平方向誤差。線性法允許層內轉向且解析積分。若 n² 在一層內恰為直線，上式即為該層的精確積分。"),
        ]),
        ("驗證、限制與重現", [
            ("h", "數值方法驗證"),
            ("p", f"均勻 n 時射線為直線，RK4 和解析終點的高度差為 {flat_error:.2e} m。取 n² = n₀² + k(z − hₑ) 時，由 q 守恆得 z″ = k/(2q²)，故解析軌跡是拋物線。用此例檢查積分步長。"),
            ("table", [("RK4 步數", "步長（m）", "終點高度絕對誤差（m）", "觀察階數")] + [
                (str(row[0]), f"{row[1]:.6g}", f"{row[4]:.3e}", "—" if row[5] is None else f"{row[5]:.3f}")
                for row in rk
            ]),
            ("p", "球面與平面距離反推逐案檢查不變量殘差，最大低於 5 × 10⁻¹⁴。模型的數值誤差與外場資料的不確定度屬不同量。NIST 指出環境輸入溫度及壓力的量測精度直接影響折射率計算。[2]"),
            ("h", "結論與限制"),
            ("p", "在本文的水平熱層模型，較熱的近地空氣使光向上偏折，足夠小的俯角能在觸地前轉向。同一物點在測試情境中有兩種觀測角，局部角放大率符號一正一負。公里尺度需檢查曲率與環境均勻性。粗分層可漏判轉向，層內線性法在本試驗大幅降低誤差。"),
            ("p", "文獻案例提供量級核對。研究未擬合完整外場溫度剖面，未量測濕度、風、湍流或路面粗糙度。天空亮度、波長色散和路面反射均會影響實際觀感。[1,2,5]"),
            ("h", "資料與重現"),
            ("p", "公開案例擷取於 2026-12-24，來源為 [1] 圖 1、3 與圖 6 討論。兩筆資料皆保留。程式掃描 36 組觀測條件、14 組距離反推與 16 組分層；曲率無解、粗層漏判均保存在輸出。執行 python main.py 可重建 CSV、圖表與交付檔，詳見 README。"),
            ("h", "參考文獻"),
            ("ref", ("[1] van der Werf, S. Y. (2011). Noninverted images in inferior mirages. Applied Optics 50, F12–F15.", PAPER_URL)),
            ("ref", ("[2] NIST. Index of Refraction of Air. Engineering Metrology Toolbox.", NIST_URL)),
            ("ref", ("[3] NASA NSSDC. Sun Fact Sheet, Earth comparison column.", EARTH_URL)),
            ("ref", ("[4] NASA Glenn Research Center. Earth Atmosphere Model, Metric Units.", AIR_URL)),
            ("ref", ("[5] Zhou, H. et al. (2011). Road surface mirage: A bunch of hot air? Chin. Sci. Bull. 56, 962–968.", ALT_URL)),
        ]),
    ]


def report_pdf(path, pages, figures):
    pdfmetrics.registerFont(TTFont("JhengHei", font_path()))
    pdfmetrics.registerFont(TTFont("JhengHeiBold", font_path(True)))
    styles = {
        "title": ParagraphStyle("Title", fontName="JhengHeiBold", fontSize=23, leading=30, spaceAfter=11, wordWrap="CJK", textColor=colors.HexColor(NAVY)),
        "subtitle": ParagraphStyle("Subtitle", fontName="JhengHei", fontSize=14, leading=20, spaceAfter=8, wordWrap="CJK", textColor=colors.HexColor(TEAL)),
        "p": ParagraphStyle("Body", fontName="JhengHei", fontSize=10.8, leading=16.3, spaceAfter=7, wordWrap="CJK"),
        "h": ParagraphStyle("Heading", fontName="JhengHeiBold", fontSize=13.5, leading=20, spaceBefore=7, spaceAfter=4, wordWrap="CJK", textColor=colors.HexColor(NAVY)),
        "eq": ParagraphStyle("Equation", fontName="JhengHei", fontSize=12, leading=18, spaceBefore=2, spaceAfter=8, leftIndent=17, wordWrap="CJK", textColor=colors.HexColor(NAVY)),
        "caption": ParagraphStyle("Caption", fontName="JhengHei", fontSize=9.3, leading=13.5, spaceAfter=8, wordWrap="CJK", textColor=colors.HexColor(MUTED)),
        "ref": ParagraphStyle("Reference", fontName="JhengHei", fontSize=9.3, leading=13.5, spaceAfter=4, wordWrap="CJK", textColor=colors.HexColor(TEAL)),
    }
    body = []
    width = 493

    def markup(value):
        sub = str.maketrans("₀ₐₑₛₜ", "0aest")
        sup = str.maketrans("⁻¹²⁴⁷⁸ᶻ", "-12478z")
        value = escape(value.replace("−", "-").replace("≤", "≦"))
        value = re.sub("[₀ₐₑₛₜ]+", lambda m: f"<sub>{m[0].translate(sub)}</sub>", value)
        return re.sub("[⁻¹²⁴⁷⁸ᶻ]+", lambda m: f"<super>{m[0].translate(sup)}</super>", value)

    for page, (title, blocks) in enumerate(pages):
        if page:
            body.append(PageBreak())
        body.append(Paragraph(escape(title), styles["title"]))
        for kind, value in blocks:
            if kind == "fig":
                location = str(figures / value)
                pixelw, pixelh = ImageReader(location).getSize()
                image = Image(location, width=475, height=475 * pixelh / pixelw)
                body.extend((image, Spacer(1, 4)))
                continue
            if kind == "table":
                count = len(value[0])
                sizing = {
                    3: (0.21, 0.33, 0.46),
                    4: (0.19, 0.21, 0.39, 0.21),
                    7: (0.11, 0.16, 0.08, 0.13, 0.14, 0.16, 0.22),
                }[count]
                body_cells = []
                for row, values in enumerate(value):
                    cells = []
                    for col, cell in enumerate(values):
                        style = ParagraphStyle(
                            "Cell", fontName="JhengHeiBold" if row == 0 else "JhengHei",
                            fontSize=9.3, leading=13, wordWrap="CJK",
                            textColor=colors.HexColor(NAVY),
                        )
                        if count in (4, 7) and col:
                            style.alignment = TA_RIGHT
                        cells.append(Paragraph(markup(cell), style))
                    body_cells.append(cells)
                table = Table(body_cells, colWidths=[width * x for x in sizing], repeatRows=1, hAlign="LEFT")
                table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF0F1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), (colors.white, colors.HexColor("#F7F8F8"))),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LINEBELOW", (0, -1), (-1, -1), 0.4, colors.HexColor(GRID)),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]))
                body.extend((table, Spacer(1, 8)))
                continue
            if kind == "ref":
                label, link = value
                body.append(Paragraph(f'<link href="{link}">{escape(label)}</link>', styles[kind]))
                continue
            body.append(Paragraph(markup(value), styles[kind]))

    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor(GRID))
        canvas.line(48, 42, A4[0] - 48, 42)
        canvas.setFillColor(colors.HexColor(MUTED))
        canvas.setFont("JhengHei", 9)
        canvas.drawString(48, 25, "大學物理期末專題")
        canvas.drawRightString(A4[0] - 48, 25, str(doc.page))

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=45, rightMargin=45, topMargin=40, bottomMargin=57,
                            title="熱路面上的下現海市蜃樓", author="大學物理期末專題")
    doc.build(body, onFirstPage=footer, onLaterPages=footer)


def tex_report(report_dir, figures, pages):
    def tex(value):
        swaps = {
            "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_",
            "²": r"\textsuperscript{2}", "⁻": r"\textsuperscript{\ensuremath{-}}", "⁷": r"\textsuperscript{7}",
            "⁸": r"\textsuperscript{8}", "¹": r"\textsuperscript{1}", "⁴": r"\textsuperscript{4}",
            "₀": r"\textsubscript{0}", "ₑ": r"\textsubscript{e}", "ₜ": r"\textsubscript{t}",
            "ₛ": r"\textsubscript{s}", "ₐ": r"\textsubscript{a}", "ᶻ": r"\textsuperscript{z}",
            "ᐟ": "/", "∞": r"\ensuremath{\infty}", "√": r"\ensuremath{\surd}",
            "∫": r"\ensuremath{\int}", "′": r"\ensuremath{\prime}", "″": r"\ensuremath{\prime\prime}",
            "α": r"\ensuremath{\alpha}", "β": r"\ensuremath{\beta}", "Δ": r"\ensuremath{\Delta}",
            "φ": r"\ensuremath{\phi}", "−": r"\ensuremath{-}", "≤": r"\ensuremath{\leq}",
            "×": r"\ensuremath{\times}", "°": r"\ensuremath{{}^{\circ}}",
        }
        return "".join(swaps.get(char, char) for char in value)

    content = [r"""\documentclass[11pt,a4paper,fontset=none]{ctexart}
\usepackage[margin=1.65cm,top=1.4cm,bottom=1.65cm]{geometry}
\usepackage{booktabs,tabularx,graphicx,amsmath,xcolor,hyperref}
\IfFontExistsTF{Noto Serif CJK TC}{\setCJKmainfont{Noto Serif CJK TC}}{%
  \IfFontExistsTF{Microsoft JhengHei}{\setCJKmainfont{Microsoft JhengHei}}{\setCJKmainfont{FandolSong-Regular}}}
\setlength{\parindent}{0pt}
\setlength{\parskip}{4pt}
\setlength{\emergencystretch}{2em}
\definecolor{navy}{HTML}{1B2A4A}
\hypersetup{colorlinks=true,urlcolor=navy}
\begin{document}"""]
    for page, (title, blocks) in enumerate(pages):
        if page:
            content.append(r"\clearpage")
        content.append(r"{\LARGE\bfseries\color{navy} " + tex(title) + r"}\par\medskip")
        for kind, value in blocks:
            if kind == "fig":
                content.append(r"\centerline{\includegraphics[width=.93\linewidth]{figures/" + value + "}}")
            elif kind == "table":
                columns = len(value[0])
                if columns == 3:
                    environment, specification = "tabularx", "lXX"
                else:
                    environment = "tabular*"
                    specification = r"@{\extracolsep{\fill}}" + {4: "lrrr", 7: "lrrrrrl"}[columns]
                content.append(r"{\small\begin{" + environment + r"}{\linewidth}{" + specification + r"}\toprule")
                for i, row in enumerate(value):
                    content.append(" & ".join(tex(cell) for cell in row) + r" \\" + (r" \midrule" if i == 0 else ""))
                content.append(r"\bottomrule\end{" + environment + r"}}\par")
            elif kind == "ref":
                label, url = value
                content.append(r"{\small\href{" + url + "}{" + tex(label) + r"}}\par")
            else:
                style = {"subtitle": r"\large", "h": r"\large\bfseries", "caption": r"\small", "eq": r"\color{navy}"}.get(kind, "")
                content.append("{" + style + " " + tex(value) + r"}\par")
    content.append(r"\end{document}")
    source = report_dir / "main.tex"
    source.write_text("\n".join(content) + "\n", encoding="utf-8")
    with ZipFile(report_dir / "overleaf_upload.zip", "w", ZIP_DEFLATED) as bundle:
        bundle.write(source, "main.tex")
        for figure in sorted(figures.glob("fig*.png")):
            bundle.write(figure, "figures/" + figure.name)


def slide_deck(path, figures, distances, images, layers):
    deck = Presentation()
    deck.slide_width = 12_192_000
    deck.slide_height = Inches(7.5)
    total = 8

    def textbox(slide, content, x, y, width, height, size, *, bold=False, color=NAVY, name="Text"):
        shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(width), Inches(height))
        shape.name = name
        frame = shape.text_frame
        frame.clear()
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.word_wrap = True
        for index, line in enumerate(content.split("\n")):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.space_after = Pt(8)
            run = paragraph.add_run()
            run.text = line
            run.font.name = "Microsoft JhengHei"
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = RGBColor.from_string(color[1:])
            east_asia = OxmlElement("a:ea")
            east_asia.set("typeface", "Microsoft JhengHei")
            run._r.get_or_add_rPr().append(east_asia)
        return shape

    def slide(title, subtitle="", notes=""):
        current = deck.slides.add_slide(deck.slide_layouts[6])
        fill = current.background.fill
        fill.solid()
        fill.fore_color.rgb = RGBColor.from_string(PAPER[1:])
        number = len(deck.slides)
        if number > 1:
            textbox(current, title, 0.6, 0.45, 12.13, 0.63, 34, bold=True, name="Title")
            if subtitle:
                textbox(current, subtitle, 0.63, 1.2, 12, 0.48, 19, color=MUTED, name="Subtitle")
            textbox(current, f"{number} / {total}", 12.14, 7.09, 0.7, 0.27, 12, color=MUTED)
        current.notes_slide.notes_text_frame.text = notes
        return current

    def chart(current, page, y=1.72, width=11.35):
        current.shapes.add_picture(str(figures / "slides" / f"chart_p{page:02}.png"),
                                   Inches((13.333333 - width) / 2), Inches(y), width=Inches(width))

    def native_table(current, table_rows):
        table = current.shapes.add_table(len(table_rows), 4, Inches(0.65), Inches(2.0), Inches(12.0), Inches(3.30)).table
        for col, width in zip(table.columns, (3.0, 2.1, 2.4, 4.5)):
            col.width = Inches(width)
        for ridx, cols in enumerate(table_rows):
            for cidx, label in enumerate(cols):
                cell = table.cell(ridx, cidx)
                cell.fill.solid()
                cell.fill.fore_color.rgb = RGBColor.from_string(("E8EEED" if ridx == 0 else PAPER[1:]))
                cell.margin_top = Inches(0.10)
                p = cell.text_frame.paragraphs[0]
                run = p.add_run()
                run.text = label
                run.font.name = "Microsoft JhengHei"
                east_asia = OxmlElement("a:ea")
                east_asia.set("typeface", "Microsoft JhengHei")
                run._r.get_or_add_rPr().append(east_asia)
                run.font.size = Pt(19)
                run.font.bold = ridx == 0
                run.font.color.rgb = RGBColor.from_string((RED if label == "超過幾何地平線" else NAVY)[1:])

    cover = slide("", notes="酷熱路面上像水面的亮帶，可以由熱空氣使天空或景物的光線彎向眼睛而形成。")
    textbox(cover, "大學物理期末專題", 0.75, 1.0, 10, 0.43, 19, color=TEAL)
    textbox(cover, "熱路面上的\n下現海市蜃樓", 0.71, 1.75, 12, 2.45, 58, bold=True, name="Title")
    textbox(cover, "以折射率剖面重建光路與倒像", 0.77, 4.6, 11, 0.63, 27, name="Subtitle")
    textbox(cover, "2026 年 12 月 26 日", 0.78, 6.18, 5, 0.36, 16, color=MUTED)

    current = slide("先定義眼睛看見的距離", "反向追跡從觀測者出發，向右是遠景，向上是離地高度",
                    "說明物點、轉向點與視線向後延伸至路面的交點。距離題沿用 van der Werf 的表觀路面距離。\n" + PAPER_URL)
    for i, (label, detail) in enumerate((
        ("物點距離", "遠景中實際光源的位置"),
        ("轉向距離", "彎曲光線的最低點位置"),
        ("表觀距離", "視線直線延長與路面的第一交點"),
    )):
        y = 2.08 + i * 1.06
        textbox(current, label, 0.83, y, 3.05, 0.6, 27, bold=True, color=TEAL if i == 2 else NAVY)
        textbox(current, detail, 4.08, y + 0.05, 8.1, 0.52, 23)
    textbox(current, "平面路面　D = 眼高 ÷ tan(俯角)", 0.83, 5.85, 11.6, 0.58, 25)

    current = slide("低折射率集中在近地熱層", "背景 30 °C、地面空氣高 20 K，熱層尺度 2 cm",
                    "溫度剖面使用 van der Werf 式 5，折射率使用式 1。說明 H 是衰減長度。\n" + PAPER_URL + "\n" + NIST_URL)
    chart(current, 3)
    textbox(current, "基準地面空氣約 50 °C，10 cm 高已接近背景溫度。", 0.72, 6.56, 11.65, 0.44, 18)

    current = slide("淺俯角與較強梯度讓光線轉向", "固定眼高 0.5 m、熱層尺度 2 cm",
                    "左圖只有最陡射線觸地。右圖固定俯角 0.28°，只改地面溫差。當 q = n(z) 會轉向。\n" + PAPER_URL)
    chart(current, 4)
    textbox(current, "基準臨界俯角 0.327°，表觀近緣 87.6 m。", 0.72, 6.56, 11.65, 0.44, 18)

    current = slide("同一物點形成正像與下方倒像", "物距 280 m，物點高 0.65 m",
                    "沿局部曲線提高物點高度。直達像仰角隨物高增加。轉向像仰角隨物高下降。兩分支求根與局部差分紀錄見 imaging_solutions.csv。")
    chart(current, 5)
    textbox(current, f"正像仰角 {(-images[0][3]):.3f}°，倒像仰角 {(-images[1][3]):.3f}°。", 0.72, 6.56, 11.65, 0.44, 18)

    current = slide("10 公里的條件取決於眼高", "球面模型，固定轉向高度 5 mm 與熱層尺度 2 cm",
                    "表中為模型反推。球面使用 NASA 的 6371 km 地球平均半徑，另加乾空氣靜力壓力。眼高 20 m 僅為可行示例。\n" + EARTH_URL)
    rows = [("表觀路面距離", "眼高", "地面溫差", "轉向距離／可見性")]
    rows += [
        (f"{row[1]:,.0f} m", f"{row[2]:g} m", "—" if row[6] is None else f"{row[6]:.4g} K",
         "超過幾何地平線" if row[8] is None else f"{row[8]:,.1f} m")
        for row in distances[1::2] if row[0] == "sphere"
    ]
    native_table(current, rows)
    textbox(current, "眼高 0.5 m 時，幾何地平線約在 2.52 km。", 0.72, 6.1, 11.65, 0.5, 22)

    current = slide("層內插值降低轉向距離誤差", "連續參考解使用折射不變量與去奇異化積分",
                    "10、20 層的中點常值法漏判轉向，無誤差點。最細網格層厚 0.391 mm。RK4 另以直線與拋物線解析特例核對。")
    chart(current, 7)
    textbox(current, f"最細網格的水平誤差由 {layers[-2][6]:.3f} m 降至 {layers[-1][6]*1000:.2f} mm。", 0.72, 6.56, 11.65, 0.44, 18)

    current = slide("結論與外場驗證", notes="有團隊分工時，先總結模型，再交由負責實驗的人介紹外場測量。現場應同時記錄溫度梯度、相機高度、路面起伏與氣象。")
    for i, (lead, detail) in enumerate((
        ("成像", "高度折射率梯度讓淺角射線轉向，並形成倒像分支。"),
        ("遠距", "10 km 的表觀位置受眼高與地球曲率約束。"),
        ("誤差", "層內線性法避免把轉向限制在分層界面。"),
        ("外場", "可用多高度溫度、相機位置與路況核對模型。"),
    )):
        y = 1.75 + i * 1.03
        textbox(current, lead, 0.8, y, 1.45, 0.49, 26, bold=True, color=TEAL)
        textbox(current, detail, 2.62, y + 0.05, 9.95, 0.56, 22)
    deck.save(path)


def render_deliverables(root, profiles, distances, images, layers, rk, flat_error, *, latex=False):
    report_dir = root / "docs" / "report"
    slides_dir = root / "docs" / "slides"
    report_dir.mkdir(parents=True, exist_ok=True)
    slides_dir.mkdir(parents=True, exist_ok=True)
    figures = root / "figures"
    pages = report_pages(profiles, distances, images, layers, rk, flat_error)
    pdf = report_dir / f"海市蜃樓_書面報告_v1.01_{DATE}_REVIEW.pdf"
    tex_report(report_dir, figures, pages)
    slide_deck(slides_dir / f"海市蜃樓_課堂簡報_v1.01_{DATE}_REVIEW.pptx", figures, distances, images, layers)
    if not latex:
        report_pdf(pdf, pages, figures)
        return
    build = root / "build"
    build.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=build, prefix="report-") as temporary:
        with ZipFile(report_dir / "overleaf_upload.zip") as archive:
            archive.extractall(temporary)
        subprocess.run(["tectonic", "--untrusted", "main.tex"], cwd=temporary, check=True)
        shutil.copyfile(Path(temporary) / "main.pdf", pdf)
