"""Editable research presentation with one argument per slide."""

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

from src.plotting import MUTED, NAVY, PAPER, TEAL


def write_slides(output, charts):
    ppt = Presentation()
    ppt.slide_width = 12_192_000
    ppt.slide_height = 6_858_000
    total = 14

    def textbox(slide, text, left, top, width, height, size, color=NAVY, *, bold=False, name="Text"):
        shape = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
        shape.name = name
        tf = shape.text_frame
        tf.word_wrap = False
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for i, line in enumerate(text.splitlines()):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(9)
            run = p.add_run()
            run.text = line
            run.font.name = "Microsoft JhengHei"
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = RGBColor.from_string(color[1:])
            ea = OxmlElement("a:ea")
            ea.set("typeface", "Microsoft JhengHei")
            run._r.get_or_add_rPr().append(ea)

    def slide(title, subtitle, notes):
        page = ppt.slides.add_slide(ppt.slide_layouts[6])
        fill = page.background.fill
        fill.solid()
        fill.fore_color.rgb = RGBColor.from_string(PAPER[1:])
        page.notes_slide.notes_text_frame.text = notes
        if title:
            textbox(page, title, .65, .48, 12.00, .66, 34, bold=True, name="Title")
            textbox(page, subtitle, .69, 1.24, 11.96, .44, 19, MUTED, name="Subtitle")
            textbox(page, f"{len(ppt.slides):02} / {total}", 11.93, 7.08, .82, .24, 12, MUTED)
        return page

    def chart(title, subtitle, figure_name, takeaway, notes):
        page = slide(title, subtitle, notes)
        page.shapes.add_picture(str(charts / "slides" / f"{figure_name}.png"), Inches(.84), Inches(1.83), width=Inches(11.65))
        textbox(page, takeaway, .71, 6.57, 11.95, .40, 19)

    def statements(title, subtitle, lines, notes):
        page = slide(title, subtitle, notes)
        for i, (lead, detail) in enumerate(lines):
            top = 2.05 + i * 1.02
            textbox(page, lead, .86, top, 2.7, .56, 26, TEAL, bold=True)
            textbox(page, detail, 3.7, top + .06, 9.15, .56, 22)

    cover = slide("", "", "開場約 20 秒。同樣看起來像積水的兩段路，遠方景物的倒像可以不一樣。")
    textbox(cover, "普通物理期末專題研究報告", .83, .95, 11.6, .45, 20, TEAL, bold=True)
    textbox(cover, "熱路面下現海市蜃樓", .78, 1.95, 12, 1.03, 53, bold=True, name="Title")
    textbox(cover, "成像、熱層反推與模型誤差", .82, 3.47, 11.1, .74, 30, name="Subtitle")
    textbox(cover, "2026 年 12 月 24 日", .84, 5.84, 9, .42, 18, MUTED)

    statements("先把三個距離分開", "反向光線由相機出發，沿水平朝遠景追跡", (
        ("物距", "指定景物在遠處的實際位置"),
        ("轉向距離", "折射光路到達最低點的水平位置"),
        ("表觀交點", "初始視線延長後與路面的第一交點"),
    ), "30 秒。這三個距離不能直接互換。100 m、1 km、10 km 的作業題採第三個口徑。")

    chart("兩種熱層在地面有相同梯度", "背景 30 °C，地面氣溫高 20 K，尺度均為 2 cm", "01_profiles",
          "有理式尾端衰減較慢，提供檢驗剖面形式的對照。",
          "30 秒。指數式源自道路文獻，有理式按同樣的地面梯度構造。https://siebrenvanderwerf.nl/docs/2011_AsphaltMirage_AO.pdf")
    chart("俯角和溫差共同決定轉向", "平面射線的轉向條件為 n(z) = q", "02_rays",
          "基準臨界俯角 0.327°，表觀近緣 87.6 m。",
          "40 秒。固定溫差改俯角，再固定角度改溫差，指出兩組觸地射線。")
    chart("同一物點可形成正像和倒像", "物距 280 m，物高 0.65 m，眼高 0.5 m", "03_two_images",
          "兩像相隔 0.2725°，分支斜率符號相反。",
          "45 秒。先看左圖路徑，再看右圖兩個交點。倒像的轉向高度 12.66 mm，表觀交點約 118.5 m。")
    chart("眼高改變可見與雙像區域", "四眼高、60 個物距、59 個物高，共 14,160 格", "04_visibility",
          "這一格網中，眼高 0.5 m 有 2,434 格雙像，1.5 m 有 1,451 格。",
          "40 秒。只有正像、無像與雙像分區由角映射的根數與斜率決定。統計格網由研究設定。")
    chart("兩道像角在折疊邊界合併", "求物高對觀測仰角映射的局部極小值", "05_fold",
          "眼高 0.5 m 時，折疊物高從 100 m 的 3.35 mm 升至 650 m 的 86.21 mm。",
          "35 秒。談物高與角度映射。光束幾何可定位焦散，亮度需考慮實際相機光圈和湍流。")
    chart("相同近緣可以給出不同成像", "兩種剖面各 34 組尺度，皆配對到近緣 87.6 m", "06_inverse",
          "再用雙像角距約束，容許誤差 ±0.01°，68 組縮至 31 組。",
          "50 秒。左圖是一項觀測對應一族解。右圖用雙像角距另作預測，56 組有雙像、12 組只剩正像。使用 0.2725° 的角距與 ±0.01° 容許誤差後剩 31 組。")
    chart("10 km 的表觀交點受眼高限制", "球面靜力乾空氣，轉向高度固定 5 mm", "07_distance",
          "眼高 0.5 m 的幾何地平線為 2.52 km；10 km 的切線眼高約 7.85 m。",
          "40 秒。20 m 眼高案例約需 1.98 K 地面溫差。100 m 與 1 km 在 0.5 m 高度的值為 19.38 K、0.1544 K。")
    chart("粗分層會漏掉應該轉向的射線", "兩方法、八個層數，另設兩條觸地對照", "08_layer_risk",
          "10 層的常值法漏判 9/14；最細網格的 P95 由 5.55 m 降至 8.01 mm。",
          "40 秒。漏判與成功追跡時的距離誤差各自呈報。1280 層時兩法分母皆為十四。")
    chart("海面角資料提供外部量級", "Fraser 表 I 的九個公開經緯儀觀測", "10_field",
          "光學地平線俯角較無大氣球面值多 0.325–0.851 mrad。",
          "35 秒。角讀值和同眼高的幾何值比較；海面資料用於角度尺度。https://doi.org/10.1364/AO.18.001724")
    chart("基準近緣對地面溫差最敏感", "固定種子 20261224，共 12,000 組輸入擾動", "11_uncertainty",
          "所設輸入範圍內，近緣中央 95% 模擬區間為 83.14–92.60 m。",
          "40 秒。五項擾動分布為獨立均勻；角線讀值另跑。近緣對薄層尺度局部不敏感，成像卻會受影響。")
    statements("三層誤差放在同一張預算表", "計算可重現，外場預測仍需同步量測", (
        ("數值", "解析解、連續積分與 RK4 檢查求解器"),
        ("輸入", "眼高、溫差、尺度、背景氣溫及氣壓"),
        ("模型", "剖面形式、球面曲率、粗糙路形和遮蔽"),
        ("實驗", "兩種眼高、兩個物距與同步多高度測溫"),
    ), "35 秒。可交棒給實測設計主講者。讓不同日期或高度保留做外部檢驗。")
    statements("近緣定得住，熱層仍有多解", "用第二個觀測量區分剖面，並先檢查眼高與曲率", (
        ("成像", "近緣相同時，遠物仍可能只有正像或同時有倒像"),
        ("遠距", "路面第一交點與物距的可見範圍須分開計算"),
        ("誤差", "逐層線性插值降低轉向距離偏差與漏判"),
    ), "25 秒。回答研究問題並回扣開場。備查：解析特例、量測表、遠距反推、數值誤差皆見書面報告。")
    assert len(ppt.slides) == total
    ppt.save(output)
