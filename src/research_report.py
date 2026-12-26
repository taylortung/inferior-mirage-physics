"""Typeset the research edition and export a self-contained LaTeX bundle."""

from collections import Counter
from math import degrees, floor, log10, radians, tan
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

from src.analysis import BASE, EYE, TARGET_X, imaging, trajectory
from src.physics_core import bisect
from src.research import ThermalLayer
from src.research_charts import risk_summary


def rows_tex(rows):
    return "\n".join(" & ".join(map(str, row)) + r" \\" for row in rows)


def fmt_sci_tex(value, digits=2):
    if value == 0:
        return "0"
    exp = floor(log10(abs(value)))
    mantissa = value / (10 ** exp)
    return rf"${mantissa:.{digits}f}\times 10^{{{exp}}}$"


def fmt_sig_tex(value, sig=3):
    if value == 0:
        return "0"
    if abs(value) < 1e-3 or abs(value) >= 1e4:
        return fmt_sci_tex(value, sig - 1)
    exp = floor(log10(abs(value)))
    decimals = max(0, sig - 1 - exp)
    return f"{value:.{decimals}f}"


def document(data, previous):
    edge = ThermalLayer().edge(EYE)
    crit_deg = degrees(BASE.critical_angle(EYE))
    inverse = data["inverse"][1]
    field = data["fraser_comparison"][1]
    paired = [row for row in inverse if row[5] is not None]
    angle_check = data["ray_verification"][1][-1]
    reference_separation = angle_check[3] - angle_check[2]
    matched_angles = [row for row in paired if abs(row[5] - reference_separation) <= .01]
    risk = risk_summary(data)
    budget = data["input_budget"][1]
    counts = Counter((r[0], r[6]) for r in data["spherical_grid"][1])

    dist_rows, conv_rows, rk_rows, flat_err = previous
    _, images = imaging()
    direct, inverted = images
    inv_near = EYE / tan(radians(inverted[3]))

    # Compute independent RK4 turn residual for the 0.28 deg reference ray.
    ref_turn_z = conv_rows[-1][7]
    ref_turn_x = conv_rows[-1][8]
    rk_turn_x = bisect(
        lambda x: trajectory(BASE, 0.28, distance=x, step=0.25)[-1][2],
        ref_turn_x - 1, ref_turn_x + 1,
    )
    rk_turn_diff = abs(rk_turn_x - ref_turn_x)

    # Extract fold heights for baseline eye = 0.5 m at 100, 280, 650 m.
    fold_lookup = {(r[0], r[1]): r[3] for r in data["fold"][1]}
    fold_100 = fold_lookup[(0.5, 100)] * 1000
    fold_280 = fold_lookup[(0.5, 280)] * 1000
    fold_650 = fold_lookup[(0.5, 650)] * 1000

    # Layer risk summary metrics (10 layers and 1280 layers).
    mid_10 = risk[0]
    mid_1280 = risk[7]
    lin_1280 = risk[15]
    p95_ratio = round(mid_1280[6] / lin_1280[6])
    single_mid_1280, single_lin_1280 = conv_rows[-2:]

    # Profile edge difference under equal nominal parameters (delta_T = 20 K, H = 0.02 m).
    profile_edge_diff = abs(ThermalLayer("exponential").edge(EYE) - ThermalLayer("rational").edge(EYE))
    edge_eye_1m = ThermalLayer().edge(1.0)

    # Fraser auxiliary ranges.
    fraser_c2h = [r[8] for r in field]
    fraser_eff = [r[9] for r in field]

    keys = {
        "CRIT_DEG": f"{crit_deg:.3f}",
        "EDGE": f"{edge:.2f}",
        "EDGE_INT": f"{edge:.0f}",
        "EDGE_1M": f"{edge_eye_1m:.1f}",
        "REF_SEP": f"{reference_separation:.4f}",
        "PAIRS": len(paired),
        "SINGLE": len(inverse) - len(paired),
        "SEPARATION": f"{min(r[5] for r in paired):.3f}--{max(r[5] for r in paired):.3f}",
        "ANGLE_MATCH": len(matched_angles),
        "SCALE_MATCH": f"{min(r[1] for r in matched_angles):.3f}--{max(r[1] for r in matched_angles):.3f}",
        "GRID_MATCH": sum(row[-1] for row in data["grid_verification"][1]),
        "GRID_TOTAL": len(data["grid_verification"][1]),
        "FIELD": f"{min(r[7] for r in field):.3f}--{max(r[7] for r in field):.3f}",
        "BIAS": f"{np.mean([r[7] for r in field]):.3f}",
        "RMSE": f"{np.sqrt(np.mean([r[7]**2 for r in field])):.3f}",
        "FRASER_C2H": f"{min(fraser_c2h):.2f}--{max(fraser_c2h):.2f}",
        "FRASER_EFF": f"{min(fraser_eff):.2f}--{max(fraser_eff):.2f}",
        "JOINT": f"{budget[0][1]:.2f}--{budget[0][3]:.2f}",
        "ANGLE": f"{budget[-1][1]:.2f}--{budget[-1][3]:.2f}",
        "MID10_MISS": mid_10[2],
        "MID10_OK": mid_10[4],
        "MID1280_P95_SHORT": f"{mid_1280[6]:.2f}",
        "MID1280_P95": f"{mid_1280[6]:.3f}",
        "LIN1280_P95_MM": f"{lin_1280[6]*1000:.2f}",
        "LIN1280_P95_M": f"{lin_1280[6]:.5f}",
        "P95_RATIO": p95_ratio,
        "SINGLE_MID_M": f"{single_mid_1280[6]:.3f}",
        "SINGLE_LIN_MM": f"{single_lin_1280[6]*1000:.2f}",
        "REF_TURN_Z_MM": f"{ref_turn_z*1000:.6f}",
        "REF_TURN_X_M": f"{ref_turn_x:.6f}",
        "RK_TURN_DIFF": fmt_sci_tex(rk_turn_diff, 2),
        "FLAT_ERR": fmt_sci_tex(flat_err, 2),
        "RK_ERR_LIST": "、".join(fmt_sci_tex(r[4], 2) for r in rk_rows),
        "RK_ORDER_RANGE": f"{min(r[5] for r in rk_rows[1:]):.2f}--{max(r[5] for r in rk_rows[1:]):.2f}",
        "DIRECT_ELEV": f"{-direct[3]:+.5f}",
        "INV_ELEV": f"{-inverted[3]:+.5f}",
        "DIRECT_SLOPE": f"{direct[4]:+.2f}",
        "INV_SLOPE": f"{inverted[4]:+.2f}",
        "DIRECT_MAG": f"{1/direct[4]:+.3f}",
        "INV_MAG": f"{1/inverted[4]:+.3f}",
        "INV_TURN_MM": f"{inverted[5]*1000:.2f}",
        "INV_NEAR_M": f"{inv_near:.1f}",
        "FOLD_100": f"{fold_100:.2f}",
        "FOLD_280": f"{fold_280:.2f}",
        "FOLD_650": f"{fold_650:.2f}",
        "PROFILE_EDGE_DIFF": f"{profile_edge_diff:.2f}",
        "VIS_ROWS_N": f"{len(data['visibility'][1]):,}",
        "FOLD_ROWS_N": f"{len(data['fold'][1]):,}",
        "SLICE_ROWS_N": f"{len(data['angular_slices'][1]):,}",
        "RAYV_ROWS_N": f"{len(data['ray_verification'][1]):,}",
        "GRIDV_ROWS_N": f"{len(data['grid_verification'][1]):,}",
        "INV_ROWS_N": f"{len(data['inverse'][1]):,}",
        "SPH_ROWS_N": f"{len(data['spherical_grid'][1]):,}",
        "RISK_ROWS_N": f"{len(data['layer_risk'][1]):,}",
        "DRAWS_ROWS_N": f"{len(data['input_draws'][1]):,}",
        "BUDGET_ROWS_N": f"{len(data['input_budget'][1]):,}",
        "FRASER_ROWS_N": f"{len(data['fraser_comparison'][1]):,}",
        "COUNT_ROWS": rows_tex([
            (f"{h:.2f}", c[False, False], c[True, False], c[False, True], c[True, True], sum(c.values()))
            for h in (.25, .5, 1., 1.5)
            for c in (Counter((bool(r[3]), bool(r[4])) for r in data["visibility"][1] if r[0] == h),)
        ]),
        "RISK_ROWS": rows_tex([
            (a[1], a[2], fmt_sig_tex(a[5], 4), fmt_sig_tex(a[6], 4),
             b[2], fmt_sig_tex(b[5], 4), fmt_sig_tex(b[6], 4))
            for a, b in zip(risk[:8], risk[8:])
        ]),
        "INVERSE_ROWS": rows_tex([
            ("指數" if r[0] == "exponential" else "有理式", f"{r[1]:.4f}", f"{r[2]:.3f}",
             "—" if r[4] is None else f"{r[4]:.3f}", r[6], "—" if r[5] is None else f"{r[5]:.4f}")
            for r in (inverse[i] for i in (0, 11, 22, 33, 34, 45, 56, 67))
        ]),
        "DIST_ROWS": rows_tex([
            ("球面" if r[0] == "sphere" else "平面", f"{r[1]:,.0f}", f"{r[2]:g}",
             "—" if r[5] is None else f"{r[5]:.5f}", "—" if r[6] is None else f"{r[6]:.5g}",
             "地平線外" if r[8] is None else f"{r[8]:,.1f}")
            for r in dist_rows[1::2]
        ]),
        "FAR_ROWS": rows_tex([
            (f"{r[1]:g}", f"{r[3]/1000:.3f}", f"{r[4]:.5f}", f"{r[5]:.4f}")
            for r in data["spherical_grid"][1] if r[0] == 10000 and r[2] == .02 and r[5] is not None
        ]),
        "RANGE_ROWS": rows_tex([
            (f"{d:,}", counts[d, "feasible"], counts[d, "outside_horizon"], counts[d, "outside_bracket"], 30)
            for d in (100, 1000, 10000)
        ]),
        "BUDGET_ROWS": rows_tex([
            (label, f"{r[1]:.3f}", f"{r[2]:.3f}", f"{r[3]:.3f}", fmt_sig_tex(r[4], 3))
            for label, r in zip(("五項聯合", "眼高", "地面溫差", "熱層尺度", "背景氣溫", "氣壓", "角線讀值"), budget)
        ]),
        "REFINE_ROWS": rows_tex([
            (r[0], f"{r[1]:g}", f"{r[2]:.8f}", f"{r[3]:.8f}", fmt_sci_tex(r[4], 2), f"{r[5]:.8f}")
            for r in data["ray_verification"][1]
        ]),
    }
    text = TEMPLATE
    for key, value in keys.items():
        text = text.replace(f"@{key}@", str(value))
    return text


TEMPLATE = r"""
\documentclass[11pt,a4paper,fontset=none]{ctexart}
\usepackage[top=2cm,bottom=2cm,left=2.10cm,right=2.10cm]{geometry}
\usepackage{amsmath,graphicx,booktabs,tabularx,xcolor,hyperref}
\IfFontExistsTF{Noto Serif CJK TC}{\setCJKmainfont{Noto Serif CJK TC}}{%
\IfFontExistsTF{Microsoft JhengHei}{\setCJKmainfont{Microsoft JhengHei}}{\setCJKmainfont{FandolSong-Regular}}}
\definecolor{navy}{HTML}{1B2A4A}
\definecolor{teal}{HTML}{117571}
\hypersetup{hypertexnames=false,colorlinks=true,linkcolor=navy,urlcolor=teal,citecolor=teal,pdftitle={熱路面下現海市蜃樓的成像、熱層反推與模型誤差}}
\setlength{\parskip}{3pt}
\setlength{\emergencystretch}{2em}
\renewcommand{\arraystretch}{1.25}
\renewcommand{\emph}[1]{#1}
\setcounter{tocdepth}{2}
\newcommand{\studyfig}[3]{\begin{figure}[!ht]\centering
\includegraphics[width=#2\linewidth]{figures/#1.png}\caption{#3}\end{figure}}
\newcommand{\tabletitle}[1]{\refstepcounter{table}{\bfseries 表 \thetable}\quad #1\par\nopagebreak\smallskip}
\newenvironment{tableblock}{\begin{center}\small\begin{minipage}{\linewidth}\centering}{\end{minipage}\end{center}}
\pagestyle{plain}
\begin{document}
\renewcommand{\contentsname}{目錄}
\renewcommand{\refname}{參考文獻}
\renewcommand{\figurename}{圖}
\begin{titlepage}
\thispagestyle{empty}\vspace*{2.2cm}
\noindent{\large\bfseries\color{teal} 普通物理期末專題研究報告}\par\vspace{1.4cm}
\noindent{\huge\bfseries\color{navy} 熱路面下現海市蜃樓\\[7pt]的成像、熱層反推與模型誤差}
\par\vspace{.65cm}\noindent\textcolor{teal}{\rule{.96\linewidth}{.55pt}}\par\vspace{.45cm}
\noindent{\Large Ray Tracing of Inferior Mirages}\par\vspace{.35cm}
\noindent{\large 近地折射率、正倒像與遠距觀測條件}
\vfill\noindent 研究版 v2.01\par\noindent 2026 年 12 月 26 日
\end{titlepage}
\pagenumbering{roman}
\section*{摘要}
在烈日下，遠處熱路面常出現積水般的亮帶。亮帶的近緣只是光線折射的一項觀測量：即使近緣完全相同，遠景的倒像仍可能出現或消失。本研究由 Fermat 原理建立平面及球面大氣的射線方程，用解析直線、拋物線、去奇異化轉向積分和獨立的 RK4 射線族驗證數值模型。

在背景 30~$^\circ$C、地面空氣高 20~K、熱層尺度 2~cm、眼高 0.5~m 的平路基準，近緣為 @EDGE@~m。物距 280~m、物高 0.65~m 時，正倒像角距為 @REF_SEP@$^\circ$。@VIS_ROWS_N@ 個物點與觀測條件表明正倒像共存區會隨眼高與物距改變。使用相同近緣反推的 @INV_ROWS_N@ 組不同剖面中，@PAIRS@ 組對該物點給出雙像，@SINGLE@ 組只有正像。公開海面經緯儀表格的九組光學地平線俯角，比無大氣球面基準大 @FIELD@~mrad；海面觀測提供角度量級，公路現場模型仍需同步測溫與攝影檢驗。

最粗的中點常值模型在十四條可轉向射線中漏判 @MID10_MISS@ 條。1280 層時，追到轉向的案例之距離誤差 P95 由常值法 @MID1280_P95_SHORT@~m 降至層內線性法 @LIN1280_P95_MM@~mm。控制假設下的近緣中央 95\% 模擬區間為 @JOINT@~m。球面中 0.5~m 眼高的幾何地平線約 2.524~km，因此 10~km 的表觀路面交點需要更高的觀測位置。

\medskip\noindent\textbf{關鍵詞}\quad 下現蜃景、梯度折射率、折疊焦散、熱層反推、靜力大氣、數值分層
\clearpage\tableofcontents\clearpage
\section*{符號與物理常數}
\addcontentsline{toc}{section}{符號與物理常數}
\noindent\begin{tabularx}{\linewidth}{l l >{\raggedright\arraybackslash}X}
\toprule 符號 & 單位 & 定義及採用值\\\midrule
$x,z$ & m & 水平朝遠景及距路面向上的座標。\\
$h_e$ & m & 眼高。基準 0.50 m 參照熱路面文獻模擬\cite{road}。\\
$x_s,z_s$ & m & 實際物點距離與高度。\\
$x_t,z_t$ & m & 光路最低點的位置。\\
$D$ & m & 視線直線延長後的第一路面交點，球面以地面弧長計。\\
$\alpha,\beta$ & rad & 觀測仰角向上為正，俯角 $\beta=-\alpha$。\\
$\beta_c$ & rad & 平路擦地的臨界俯角。\\
$q$ & 1 或 m & 平面 $n\cos\alpha$ 或球面 $nr\cos\alpha$。\\
$T_\infty$ & K & 背景氣溫 303.15 K，本研究選定值。\\
$\Delta T,H$ & K、m & 接地空氣和背景溫差與近地尺度。基準 20 K、0.02 m\cite{road}。\\
$A$ & K/Pa & 可見光乾空氣係數 $7.872\times10^{-7}$，原文係數轉為 Pa\cite{road}。\\
$P_0$ & Pa & 標準氣壓 101\,325 Pa，本研究選定值。\\
$R$ & m & 平均地球半徑 $6.371\times10^6$\cite{radius}。\\
$g,R_a$ & SI & 標準重力 9.80665~m\,s$^{-2}$ 與乾空氣氣體常數 287.05~J\,kg$^{-1}$\,K$^{-1}$\cite{air}。\\
$M_\alpha$ & rad/m & 固定物距下的角放大率 $d\alpha/dz_s$。\\\bottomrule
\end{tabularx}
\par 內部計算用 SI；以度、毫弧度或毫米呈現者附標示。模型的地面溫度指接地空氣邊界，實測柏油表面溫度另有物理意義。

\clearpage\pagenumbering{arabic}
\section{緒論與研究設計}
\subsection{從光路轉向到真正成像}
光線在熱層上轉向是初值問題；指定物點到眼睛是否有一路或多路是邊值問題。本研究利用光路可逆性，由眼睛沿不同仰角反向發射射線，在遠方垂直面找對應物點。同一物高的射線只有一條時只有單像；若有兩條、角放大率符號相反，便可形成正倒雙像。遠方如積水的亮帶還取決於背景、湍流、道路起伏和掠射散射。公路研究觀察到起伏可產生破碎條紋與局部正像\cite{road}，冬季路面場景亦有表面光學所致的類似外觀\cite{zhou}。

\subsection{五項定量研究問題}
\begin{enumerate}
\item 氣溫和折射率如何隨高度改變？哪些入射俯角和熱層梯度可在地面以上轉向？
\item 指定物距、物高、眼高後，哪些組合有正像、倒像或不可見區？折疊焦散在哪裡？
\item 若只知道表觀近緣，能否分辨熱層厚度？加入同一物點的雙像角距會得到哪些額外約束？
\item 100 m、1 km、10 km 的表觀交點有哪些平面與球面可行條件？
\item 各層厚與各入射角的事件和距離誤差是多少？分層、觀測輸入及剖面簡化各影響哪個可觀測量？
\end{enumerate}

\subsection{數值實驗與外部觀測}
主模型的溫度剖面參數來自公開公路文獻的模擬條件。海面經緯儀角度用於比較幾何基準與實際角度，機場觀測提供公里尺度物距對照。遠景、轉向點與表觀路面交點分開計算。大氣剖面採水平且平穩；解析驗證檢查指定方程的正確實作，實地預測則取決於是否有同時空量得的氣溫、風和地形。

\clearpage
\section{物理理論模型}
\subsection{Fermat 原理、臨界角與近緣}
固定波長下，射線令光學長度 $\int n\,ds$ 平穩。平面分層 $n=n(z)$，以 $x$ 參數化後 $L=n(z)\sqrt{1+(dz/dx)^2}$。由 $L$ 不顯含 $x$ 可得
\begin{equation}
q=\frac{n(z)}{\sqrt{1+(dz/dx)^2}}=n(z)\cos\alpha,\qquad
\frac{dz}{dx}=\tan\alpha,\qquad
\frac{d\alpha}{dx}=\frac{1}{n}\frac{dn}{dz}.
\end{equation}
若 $n(z)$ 向上嚴格增加，下行射線進入低折射率區，$\alpha$ 隨 $x$ 增加。轉向點滿足 $q=n(z_t)$。擦地與表觀近緣分別為
\[
\beta_c=\arccos \!\left(\frac{n(0)}{n(h_e)}\right),\quad D_c=\frac{h_e}{\tan\beta_c}.
\]
$0<\beta<\beta_c$ 在地面上轉向，$\beta>\beta_c$ 觸地。令 $\Delta n=n(h_e)-n(0)$，在小角與小折射率差時 $\beta_c^2\simeq2\Delta n/n(h_e)$，因此近緣對剖面主要提供一個兩端折射率差的約束。

\subsection{配對溫度剖面與折射率}
乾空氣可見光近似 $n-1=AP/T$。NIST 的完整計算另處理濕度、色散和氣體非理想項\cite{nist}。本研究固定 $A$，指數剖面參照公開公路研究；有理式作為本文的結構對照：
\[
T_E(z)=T_\infty+\Delta T\,e^{-z/H},\qquad
T_R(z)=T_\infty+\Delta T(1+z/(2H))^{-2}.
\]
兩式地面氣溫、地面梯度 $-\Delta T/H$ 及遠場極限相同，尾端衰減不同。$H$ 在兩式具有一致的局部斜率定義；在指數式也代表 e-folding 高度。近地層的真實剖面及粗糙遮蔽可能更複雜\cite{young}。
\studyfig{01_profiles}{.95}{同地面溫差與地面梯度的剖面對照，$\Delta T=20$ K、$H=0.02$ m。}

\clearpage
\subsection{球面靜力與可見幾何}
用 $r=R+z$ 與地心角 $\phi$ 描述球面。角向對稱給出 $q=nr\cos\alpha$。令 $x=R\phi$ 則
\[
\frac{dz}{dx}=\frac rR\tan\alpha,\qquad
\frac{d\alpha}{dx}=\frac rR\,\frac{n'}{n}+\frac1R,\qquad
P(z)=P_0\exp\!\left[-\frac{g}{R_a}\int_0^z \frac{dz'}{T(z')}\right].
\]
最後一式由乾空氣狀態式代入靜力方程後積分得到。第一地面交點的俯角為
\begin{equation}
\tan\beta=\frac{h_e+R(1-\cos\phi)}{R\sin\phi},\qquad
D\le R\arccos\!\left(\frac R{R+h_e}\right).
\end{equation}
轉向另解 $q=n(z_t)(R+z_t)$。距離上限只約束視線的第一路面交點；高於地表的遠物可以有不同的可見範圍。

\begin{tableblock}
\tabletitle{熱層、地球曲率與氣壓的量級}
\begin{tabularx}{.96\linewidth}{l >{\raggedright\arraybackslash}X >{\raggedright\arraybackslash}X}\toprule
效應 & 基準量級 & 判讀\\\midrule
熱層梯度 & $z=0$ 時 $dn/dz\approx7.64\times10^{-4}$~m$^{-1}$ & 近地熱層中的主要彎光項。\\
球面曲率 & $1/R=1.57\times10^{-7}$~m$^{-1}$ & 傳播距離長時，影響第一路面交點。\\
背景靜力 & 30~$^\circ$C 附近，$|dn/dz|\approx3.0\times10^{-8}$~m$^{-1}$ & 近地強熱層中小，弱溫差遠距反推需保留。\\
切線落差 & $D^2/(2R)$；100 m、1 km、10 km 約 0.00078、0.078、7.85 m & 用落差與眼高之比評估平面近似。\\
\bottomrule\end{tabularx}
\end{tableblock}

\subsection{角映射、折疊與可見性}
在固定物距 $x_s$ 計算 $z_s(\alpha)$。同一目標高度和該曲線的交點是不同的像角。$dz_s/d\alpha$ 的正負對應正倒像， $M_\alpha$ 是它的倒數。局部極小處 $dz_s/d\alpha=0$，兩根合併，是本文的折疊焦散。該處的幾何放大率形式上變大，實際成像受光圈、模糊、景物對比與湍流約束。相關觀測分類與焦散見 \cite{regions,locus}。

\clearpage
\section{數值方法與收斂驗證}
\subsection{解析特例與連續轉向積分}
光線以四階 Runge--Kutta 法積分到指定物平面。單光線觸地時，以跨界步的三次 Hermite 高度插值定位。成像射線族在步末低於路面或步內三次 Hermite 高度極小值觸地時移除，並以角網與步長雙重加密檢驗代表物點。連續基準直接解轉向高度後積分
\[
x_t=\int_{z_t}^{h_e}\frac{q\,dz}{\sqrt{n(z)^2-q^2}}.
\]
令 $z=z_t+u^2$ 消去轉向端的平方根奇異性；球面轉向積分亦使用解析導數與無相消折射率差計算。基準 0.28$^\circ$ 的最低點位於 @REF_TURN_Z_MM@ mm、@REF_TURN_X_M@ m。Simpson 4096 與 8192 格的距離差低於 $10^{-8}$ m；獨立 RK4 解的轉向位置與此相差約 @RK_TURN_DIFF@ m。

均勻空氣的解析射線為直線，終點高度差約 @FLAT_ERR@ m。對 $n^2=n_e^2+k(z-h_e)$，有 $z''=k/(2q^2)$，解析解為 $z=h_e+x\tan\alpha_0+kx^2/(4q^2)$。以 8、16、32、64 步積分 35 m 時，終點高度誤差為 @RK_ERR_LIST@ m，觀察到 @RK_ORDER_RANGE@ 階。

\begin{tableblock}
\tabletitle{280 m 代表目標的角網加密檢驗}
\begin{tabular}{rrrrrr}\toprule
角網倍率 & $\Delta x$ (m) & 倒像 ($^\circ$) & 正像 ($^\circ$) & 最大角差 ($^\circ$) & 折疊物高 (m)\\\midrule
@REFINE_ROWS@
\bottomrule\end{tabular}
\end{tableblock}
代表條件為眼高 0.5 m、物距 280 m、物高 0.65 m。最大角差以單光線角度求根作比較；表中兩個最高解析度的折疊物高差小於 $10^{-4}$ m。另在四眼高、四物距與五物高中將角網密度加倍、水平步長減半，@GRID_TOTAL@ 格中 @GRID_MATCH@ 格的正倒像分類一致。分類圖仍可能跨過窄分界，統計只對指定格網成立。

\subsection{分層求解方式}
中點常值法逐層使用固定 $n$ 並定位到界面。層內線性法以端點的 $n^2$ 內插，轉向層可直接求解。在任一線性段
\[
\Delta x=\frac{2q\Delta z}{\sqrt{n_{\text{上}}^2-q^2}+\sqrt{n_{\text{下}}^2-q^2}}.
\]
兩法在各自的起始層設定同一入射角，中點法使用中點折射率初始化 $q$，線性法起始端點對齊眼高。角度測試使用 14 條真值可轉向與 2 條觸地射線、8 組分層數、2 種方法，共 @RISK_ROWS_N@ 例，統計保留漏判及有號誤差。

\clearpage
\subsection{全角掃描的漏判及距離誤差}
\studyfig{08_layer_risk}{.96}{左：14 條可轉向射線的漏判數。右：各方法成功轉向樣本的距離絕對誤差 P95。每組另有兩條觸地對照。}
\begin{tableblock}
\tabletitle{分層漏判與成功轉向距離誤差}
\begin{tabular}{rrrrrrr}\toprule
 & \multicolumn{3}{c}{中點常值法} & \multicolumn{3}{c}{層內線性 $n^2$}\\
\cmidrule(lr){2-4}\cmidrule(lr){5-7}
層數 & 漏判 & 中位 (m) & P95 (m) & 漏判 & 中位 (m) & P95 (m)\\\midrule
@RISK_ROWS@
\bottomrule\end{tabular}
\end{tableblock}
在十層網格中，常值法只成功定位 @MID10_OK@ 條轉向，其 P95 的分母為 @MID10_OK@；線性法成功定位十四條。兩種方法皆沒有把觸地對照誤判為轉向。轉向附近小分母放大水平誤差，加密常值網格時，界面相對真實轉向點的位移能造成局部反彈。1280 層皆找到十四個轉向點，可以直接對比 @MID1280_P95@ m 與 @LIN1280_P95_M@ m 的 P95，約差 @P95_RATIO@ 倍。個別 0.28$^\circ$ 範例的 @SINGLE_MID_M@ m 對 @SINGLE_LIN_MM@ mm 見附錄，分母是單條射線。

\clearpage
\section{公開觀測與外部基線}
\subsection{欄位、納入規則與文獻設定}
Fraser 表 I 提供公開的儀器高度、光學地平線與折疊俯角\cite{fraser}。逐列擷取日期、時刻、目標代號和三個量測欄，九筆全部保留；同日量測可能相關。原作者算得的溫差和預測距離未當作量測欄使用。本文從儀器高度算無大氣球面切線作反事實。公路光路採 van der Werf 圖 3 公開的近地尺度、溫差與眼高作模擬條件\cite{road}。
\studyfig{10_field}{.96}{公開角資料。左：幾何基準與光學地平線。右：同列光學地平線和折疊的角距。}

\subsection{角度偏差、有效折射率差與外推限制}
觀測光學地平線俯角比球面無大氣幾何值大 @FIELD@ mrad，平均有號差 @BIAS@ mrad，RMSE @RMSE@ mrad。九筆觀測的光學地平線至折疊角距為 @FRASER_C2H@ mrad。若把光學地平線視為球面擦地，可用
\[
\Delta n/n_e=1-(1+h_e/R)\cos\beta_{\rm opt}
\]
估算曲率校正後的有效總折射率差，該批約 @FRASER_EFF@ ppm。遮蔽導致地平線偏移時，代理值會受影響。這裡的 RMSE 指光學讀值與無大氣幾何基準的差。

公路文獻在眼高 1 m、背景 300 K、地面 320 K 給出約 175 m 的理想近緣，照片裡約 160 m 的反射特徵伴隨局部路面起伏\cite{road}。同眼高下本文基準算得約 @EDGE_1M@ m。Vollmer 等人在機場同時拍攝了約 1--3.4 km 物距的可見光與紅外蜃景\cite{vollmer}。這些案例提供各自的觀測尺度；跨表面或跨物理量的差不合成預測誤差。

\clearpage
\section{基準光路、雙像分區與焦散}
\subsection{受控反事實與代表物點}
基準在 0、2、10 cm 處的折射率約為 1.00024683、1.00025688、1.00026300。移除熱梯度可移除平路的內部轉向。固定 20 K 時，0.18$^\circ$ 和 0.28$^\circ$ 轉向，0.38$^\circ$ 觸地。固定 0.28$^\circ$ 時，10 K 觸地，20 K 與 30 K 轉向，後者更早上彎且最低點較高。
\studyfig{02_rays}{.92}{左固定溫差掃描俯角，右固定俯角、改變溫差並放大轉向附近。}

眼高 0.5 m、物距 280 m、物高 0.65 m 時，像角為 $@DIRECT_ELEV@^\circ$ 與 $@INV_ELEV@^\circ$，差 @REF_SEP@$^\circ$；物高對仰角斜率各為 $@DIRECT_SLOPE@$ 和 $@INV_SLOPE@$ m/度。有號角放大率約 $@DIRECT_MAG@$ 和 $@INV_MAG@$ 度/m。倒像射線最低點高度 @INV_TURN_MM@ mm，視線延長至路面約 @INV_NEAR_M@ m。
\studyfig{03_two_images}{.92}{同一物點的兩條光路，以及兩像位於物高—像角映射的不同斜率分支。}

\clearpage
\subsection{成像區、眼高與折疊位置}
使用四種眼高、60 個物距和 59 個物高，共 @VIS_ROWS_N@ 個網格條件。基準眼高 0.5 m 的折疊物高從 100 m 時的 @FOLD_100@ mm，向遠處升到 280 m 的 @FOLD_280@ mm、650 m 的 @FOLD_650@ mm。折疊角向水平線靠近，近地部分可先失去像，物點較高時仍有雙像。
\studyfig{05_fold}{.90}{左：眼高 0.5 m 的像角映射。右：不同眼高的折疊物高。未畫的區段未找到映射內部極小點。}
\studyfig{04_visibility}{.90}{兩個眼高的可見性分區。紅點為 280 m、0.65 m。以角映射的根數及其局部斜率判定。}
\begin{tableblock}
\tabletitle{成像分類在 @VIS_ROWS_N@ 個測試格點的分布}
\begin{tabular}{rrrrrr}\toprule 眼高 (m) & 無像 & 僅正像 & 僅倒像 & 正倒雙像 & 合計\\\midrule
@COUNT_ROWS@
\bottomrule\end{tabular}
\end{tableblock}
四組均無僅倒像格點，這是本剖面與觀測網格的結果。角域覆蓋本次眼高、物距與物高範圍內的直達視線，離散角網及步長仍可能漏掉極窄的像分支。文獻有其他剖面與物點位置的觀測分區\cite{regions}。相圖所示為光路連通性，實際亮度另取決於場景和大氣條件。

\clearpage
\section{熱層反推與公里尺度觀測}
\subsection{相同近緣的多解性}
固定 $D_c=@EDGE@$ m、眼高、背景氣溫及氣壓。對兩種剖面各取 34 個對數尺度 $H=0.006$--0.35 m，逐一解可重現 $D_c$ 的溫差。@INV_ROWS_N@ 組近緣誤差均在 $10^{-9}$ m 內，這是演算法容許值。固定 280 m、0.65 m 的物點後，@PAIRS@ 組可見雙像，角距為 @SEPARATION@$^\circ$；@SINGLE@ 組僅可見正像。若固定同一 $\Delta T=20$ K 和 $H=0.02$ m，兩種剖面的近緣只差約 @PROFILE_EDGE_DIFF@ m。
\studyfig{06_inverse}{.95}{相容近緣的解族及雙像角距。有角距點代表對指定物點存在兩像。}
\begin{tableblock}
\tabletitle{相同近緣下的代表剖面與成像條件}
\begin{tabular}{lrrrrr}\toprule
剖面 & $H$ (m) & $\Delta T$ (K) & 折疊物高 (m) & 影像數 & 角距 ($^\circ$)\\\midrule
@INVERSE_ROWS@
\bottomrule\end{tabular}
\end{tableblock}
表中列每個剖面的第 1、12、23、34 個尺度。若另要求雙像角距與基準 @REF_SEP@$^\circ$ 相差不超過 0.01$^\circ$，@INV_ROWS_N@ 組中保留 @ANGLE_MATCH@ 組，篩出的 $H$ 仍跨 @SCALE_MATCH@ m。角距曲線重疊及非單調時，單添角距未必能唯一決定剖面。可增加另一物距的像角或另一眼高下的近緣。

\clearpage
\subsection{100 m、1 km、10 km 的條件}
\begingroup
\renewcommand{\arraystretch}{1.06}
固定轉向高度 5 mm，反推可匹配表觀路面交點的溫差。下表取 $H=0.02$ m；另有擦地 $z_t=0$ 的比較資料。表觀交點與實際光路最低點的位置可以不同。
\begin{tableblock}
\tabletitle{固定 5 mm 轉向及 2 cm 尺度的反推案例}
\begin{tabular}{lrrrrl}\toprule 路面 & $D$ (m) & 眼高 (m) & 俯角 ($^\circ$) & $\Delta T$ (K) & $x_t$ (m)\\\midrule
@DIST_ROWS@
\bottomrule\end{tabular}
\end{tableblock}
以 0.5 m 眼高觀察球面，10 km 超過 2.524 km 的幾何地平線。10 km 第一交點的眼高切線下限為 $R[\sec(D/R)-1]\approx7.85$ m。保持相同尺度時，提高眼高得到下列條件：
\begin{tableblock}
\tabletitle{10 km 表觀交點的球面條件}
\begin{tabular}{rrrr}\toprule 眼高 (m) & 地平線 (km) & 俯角 ($^\circ$) & 5 mm 轉向 $\Delta T$ (K)\\\midrule
@FAR_ROWS@
\bottomrule\end{tabular}
\end{tableblock}
\studyfig{07_distance}{.80}{球面下的幾何可行上限與 $H=0.02$ m 的溫差。只在 $0\le\Delta T\le70$ K 的約束範圍內列解。}
十個眼高、三種尺度的球面掃描把幾何無解和溫差窗外分開：
\begin{tableblock}
\tabletitle{@SPH_ROWS_N@ 組球面條件的可行性分類}
\begin{tabular}{rrrrr}\toprule $D$ (m) & 可行 & 地平線外 & 溫差窗外 & 合計\\\midrule
@RANGE_ROWS@
\bottomrule\end{tabular}
\end{tableblock}
\endgroup

\clearpage
\section{敏感度、誤差預算與實測設計}
\subsection{輸入擾動與角度讀值}
以基準值為中心：眼高 $\pm0.01$ m、地面溫差 $\pm2$ K、尺度 $\pm0.004$ m、背景溫度 $\pm2$ K、氣壓 $\pm800$ Pa。各項採獨立均勻擾動，種子 20261224，使用 @DRAWS_ROWS_N@ 組。單變量以相同樣本逐一固定其他參數。另假設角線讀值 $\pm0.01^\circ$ 均勻擾動，計算近緣讀值的 95\% 模擬區間。數值為對應假設下的經驗分位數。
\begin{tableblock}
\tabletitle{近緣對各擾動的模擬分布}
\begin{tabular}{lrrrr}\toprule 來源 & P2.5 (m) & 中位 (m) & P97.5 (m) & 標準差 (m)\\\midrule
@BUDGET_ROWS@
\bottomrule\end{tabular}
\end{tableblock}
\studyfig{11_uncertainty}{.94}{左：近緣的中央 95\% 模擬區間。右：@DRAWS_ROWS_N@ 組聯合擾動所得近緣分布。}
基準眼高約為熱層尺度 25 倍，眼高端折射率接近背景。小幅改變 $H$ 幾乎不移動近緣；全尺度反推卻顯示 $H$ 可改變成像。所設範圍內近緣對溫差和眼高較敏感。角度單獨擾動的區間 @ANGLE@ m；平面小角下近似 $\delta D\approx -D^2\delta\beta/h_e$，遠距的角度量測要求更嚴格。

\clearpage
\subsection{三層誤差預算}
\begin{tableblock}
\tabletitle{數值、觀測輸入與模型的誤差預算}
\begin{tabularx}{.98\linewidth}{l >{\raggedright\arraybackslash}X >{\raggedright\arraybackslash}X}\toprule
層級 & 代表量級 & 適用判斷\\\midrule
數值積分 & 完整基準轉向距離 RK4 和連續積分差約 @RK_TURN_DIFF@ m。 & 驗證射線方程與事件求解的一致性。\\
數值分層 & 1280 層全角 P95 為 @MID1280_P95@ m 對 @LIN1280_P95_M@ m；粗層會漏判。 & 離散剖面在近臨界角的定位和分類誤差。\\
輸入量測 & 近緣聯合區間 @JOINT@ m；角讀值區間 @ANGLE@ m。 & 取決於預設擾動範圍和相互獨立假設。\\
物理剖面 & 同近緣的剖面可產生一到兩個像。 & 單一近緣無法區分熱層尾端；需新增物點角度。\\
幾何模型 & 球面 10 km 時相對切線落差約 7.85 m。 & 評估遠距第一地面交點，局部起伏須另測。\\
外部基準 & 海面光學地平線和無大氣基準平均差 @BIAS@ mrad。 & 外場角度量級，受場景及取樣條件限制。\\
\bottomrule\end{tabularx}
\end{tableblock}

\subsection{外場量測與後續驗證}
在可安全架設設備的封閉場地，以已知高度的垂直目標作物點。設兩個相機高度與兩處物距，量測相機水平零點、道路縱向高程、風和氣壓。同步記錄靠近路面 5、10、20、50、100 mm 與眼高處的遮輻射空氣溫度。自畫面量近緣俯角、正倒像角及遮蔽位置。用部分時段校準剖面，保留另一天或另兩種相機位置作外部檢驗，以相同物點的角度偏差、MAE、RMSE 報告並保存未成像條件。量測規格應先由預期角距及設備角解析度確定。

\section{結論}
基準熱路面模型的臨界俯角約 @CRIT_DEG@$^\circ$，眼高 0.5 m 的表觀近緣約 @EDGE_INT@ m。倒像是否存在還取決於整條剖面和物點幾何。相同近緣的 @INV_ROWS_N@ 組反推剖面對同一物點產生一像或兩像，因此觀測須加入其他物距或角度才有機會縮小解族。公里尺度的第一路面交點需檢查眼高與曲率。垂直層內線性法改善全角分層誤差與漏判風險，外場誤差仍主要由環境與觀測條件界定。

\clearpage\appendix
\section{重現方式與補充數據}
於根目錄執行 \textbf{python main\_v2.py} 以重建 CSV、雙軌圖片、LaTeX、PDF 與可編輯簡報。原始角資料來源、欄位與資料口徑見 \textbf{data/raw/README.md}。輸出保存完整格網與失敗案例。
\begin{tableblock}
\tabletitle{第二版可重現數據}
\begin{tabularx}{.97\linewidth}{l l X}\toprule
CSV 組別 & 列數 & 內容\\\midrule
visibility, fold & @VIS_ROWS_N@、@FOLD_ROWS_N@ & 成像格網及折疊座標。\\
angular\_slices, ray\_verification & @SLICE_ROWS_N@、@RAYV_ROWS_N@ & 各物平面像角映射及代表根加密。\\
grid\_verification & @GRIDV_ROWS_N@ & 成像分類的角網與步長交叉檢查。\\
inverse, spherical\_grid & @INV_ROWS_N@、@SPH_ROWS_N@ & 同近緣解族和遠距條件。\\
layer\_risk & @RISK_ROWS_N@ & 含漏判、事件位置與有號誤差。\\
input\_draws, input\_budget & @DRAWS_ROWS_N@、@BUDGET_ROWS_N@ & 情境輸入、輸出與分位數。\\
fraser\_comparison & @FRASER_ROWS_N@ & 公開角讀值及幾何基線對照。\\
\bottomrule\end{tabularx}
\end{tableblock}
\studyfig{09_layer_reference}{.94}{單條 0.28$^\circ$ 代表射線的轉向高度和距離誤差。常值法漏判的兩個粗層沒有定義上述誤差，仍保留在表。}

\clearpage
\begin{thebibliography}{99}
\bibitem{road} S. Y. van der Werf, Noninverted images in inferior mirages, \emph{Applied Optics} 50, F12--F15 (2011). \href{https://siebrenvanderwerf.nl/docs/2011_AsphaltMirage_AO.pdf}{公開全文}.
\bibitem{fraser} A. B. Fraser, Simple solution for obtaining a temperature profile from the inferior mirage, \emph{Applied Optics} 18, 1724--1731 (1979). \href{https://doi.org/10.1364/AO.18.001724}{DOI 10.1364/AO.18.001724}. 表 I 為角資料來源。
\bibitem{regions} A. Cruzado, A. Cesanelli, and C. A. Paola, Light refraction in the earth's atmosphere II. Inferior mirages: regions for images and objects observation, \emph{Revista Mexicana de Física} 69, 061303 (2023). \href{https://doi.org/10.31349/RevMexFis.69.061303}{DOI 10.31349/RevMexFis.69.061303}.
\bibitem{locus} C. A. Paola, A. Cruzado, and A. Cesanelli, Light refraction in the Earth's atmosphere III. Inferior mirages: images locus, \emph{Revista Mexicana de Física} 70, 031301 (2024). \href{https://doi.org/10.31349/revmexfis.70.031301}{DOI 10.31349/revmexfis.70.031301}.
\bibitem{young} A. T. Young, Inferior mirages: an improved model, \emph{Applied Optics} 54, B170--B176 (2015). \href{https://doi.org/10.1364/AO.54.00B170}{DOI 10.1364/AO.54.00B170}.
\bibitem{vollmer} M. Vollmer, J. A. Shaw, and P. W. Nugent, Visible and invisible mirages: comparing inferior mirages in the visible and thermal infrared, \emph{Applied Optics} 54, B76--B84 (2015). \href{https://doi.org/10.1364/AO.54.000B76}{DOI 10.1364/AO.54.000B76}.
\bibitem{zhou} H. Zhou et al., Road surface mirage: A bunch of hot air?, \emph{Chinese Science Bulletin} 56, 962--968 (2011). \href{https://doi.org/10.1007/s11434-011-4347-9}{DOI 10.1007/s11434-011-4347-9}.
\bibitem{nist} NIST, Index of Refraction of Air, Engineering Metrology Toolbox. \href{https://emtoolbox.nist.gov/wavelength/documentation.asp}{技術說明}.
\bibitem{radius} NASA NSSDC, Sun Fact Sheet, Earth comparison column. \href{https://nssdc.gsfc.nasa.gov/planetary/factsheet/sunfact.html}{地球平均半徑}.
\bibitem{air} NASA Glenn, Earth Atmosphere Model, Metric Units. \href{https://www.grc.nasa.gov/www/k-12/airplane/atmosmet.html}{標準大氣與狀態式}.
\end{thebibliography}
\end{document}
"""


def write_report(folder, charts, data, previous):
    folder.mkdir(parents=True, exist_ok=True)
    filename = folder / "main.tex"
    filename.write_text(document(data, previous), encoding="utf-8")
    with ZipFile(folder / "overleaf_upload_v2.zip", "w", ZIP_DEFLATED) as bundle:
        bundle.write(filename, "main.tex")
        for figure in sorted(charts.glob("*.png")):
            bundle.write(figure, "figures/" + figure.name)
