# 熱路面上的下現海市蜃樓

大學物理期末專題。以分層空氣的梯度折射率追跡光線，分析俯角、溫度梯度、眼高、表觀距離與數值誤差。

## 第二版研究交付

- [詳細研究計畫](PLAN_v2.md) · [研究報告 PDF（v2.01）](docs/report/v2/海市蜃樓_研究報告_v2.01_20261226_REVIEW.pdf) · [LaTeX 上傳包](docs/report/v2/overleaf_upload_v2.zip)
- [可編輯簡報及逐頁講者備忘（v2.01，字體內嵌）](docs/slides/v2/海市蜃樓_研究簡報_v2.01_20261226_REVIEW.pptx) · [簡報 PDF 備份](docs/slides/v2/海市蜃樓_研究簡報_v2.01_20261226_REVIEW.pdf)
- [第二版驗收紀錄](docs/REVIEW_v2.md) · [逐章審查修正紀錄](docs/審查修正紀錄_v2.md)
- 加深項目包括雙像與折疊分區、兩種剖面的反推退化、球面遠距可行性、分層漏判、公開經緯儀觀測角、敏感度和三層誤差預算。

在相同字型與 Python 環境中安裝鎖定依賴後執行 `python main_v2.py`，需要 Tectonic 可執行檔。首次編譯可能需取得 LaTeX 套件。只要產出圖表、CSV、LaTeX 及簡報時可加 `--sources-only`。第二版在獨立資料夾輸出，第一版仍可用 `main.py` 重現。

| 第二版數據 | 內容 |
| --- | --- |
| [成像分區](data/processed/v2/visibility.csv) · [折疊](data/processed/v2/fold.csv) | 四種眼高、60 物距、59 物高。像數按角映射根數及角放大率符號判定。 |
| [成像驗證](data/processed/v2/ray_verification.csv) · [80 格加密複查](data/processed/v2/grid_verification.csv) | 步長、角網加密及與單光線角求根的比較。 |
| [反推同近緣解族](data/processed/v2/inverse.csv) · [球面條件](data/processed/v2/spherical_grid.csv) | 溫差與尺度相容解、像數及角距；保留幾何及溫差範圍無解。 |
| [分層全角試驗](data/processed/v2/layer_risk.csv) · [分層摘要](data/processed/v2/layer_summary.csv) | 真值分類、漏判及有號誤差。P95 只使用成功轉向列，逐組列分母。 |
| [公開角度比較](data/processed/v2/fraser_comparison.csv) · [敏感度摘要](data/processed/v2/input_budget.csv) | 海面觀測與理想球面比較；假設擾動的模擬區間。 |

## 第一版重現

在專案根目錄運行以下命令。已在 Windows 與 Python 3.12.16 的內建工作環境驗證。圖表與 PDF 使用微軟正黑體，預設讀取 Windows 字型目錄。可用 `MIRAGE_FONT_DIR` 指向含 `msjh.ttc`、`msjhbd.ttc` 的其他目錄。

```powershell
python -m pip install -r requirements-lock.txt
python main.py --latex
```

專案可用既有 Python 環境，也可在非雲端同步目錄建立虛擬環境。`--latex` 使用 Tectonic 編譯交付版 PDF，首次執行可能需要下載 LaTeX 套件。執行 `python main.py` 則以 ReportLab 離線重建同內容的 PDF。腳本會核對樣本數、反推殘差、倒像分支、分層改善和積分器的解析驗證。

## 交付

- [執行計畫](PLAN.md) 與 [驗收紀錄](docs/REVIEW.md)
- [書面報告（v1.01）](docs/report/海市蜃樓_書面報告_v1.01_20261226_REVIEW.pdf) 與 [LaTeX 上傳包](docs/report/overleaf_upload.zip)。解壓後在包的根目錄以 XeLaTeX 編譯 `main.tex`。
- [可編輯簡報（v1.01，字體內嵌）](docs/slides/海市蜃樓_課堂簡報_v1.01_20261226_REVIEW.pptx) · [簡報 PDF 備份](docs/slides/海市蜃樓_課堂簡報_v1.01_20261226_REVIEW.pdf) 與 [上台講稿](docs/slides/簡報規劃與講稿.md)

## 數值輸出

| 檔案 | 口徑 |
| --- | --- |
| [公開案例](data/raw/README.md) | 論文公開案例 2 筆。保留原作者照片估計與模擬參數。 |
| [剖面](data/processed/profile.csv) | 高度、攝氏溫度、折射率及其梯度，11 個高度點。 |
| [角度、梯度掃描光路](data/processed/ray_paths.csv) | 6 組出射條件，每筆包含水平距離、高度與有號斜角。光路在觸地或繪圖邊界終止。 |
| [臨界角與表觀近緣](data/processed/near_edge.csv) | 3 種眼高、3 種熱層尺度、4 種地面溫差，共 36 組。 |
| [成像角度掃描](data/processed/imaging_map.csv) 與 [兩個成像解](data/processed/imaging_solutions.csv) | 固定物距 280 m，掃描 651 個俯角，627 條到達物平面，24 條先觸地。固定物高 0.65 m 時求得正像及倒像分支。 |
| [距離反推](data/processed/distance.csv) | 平面和球面共 14 組條件，含 0.5 m 眼高在 10 km 的兩個幾何無解。 `turn_distance_m` 為最低點位置，`apparent_m` 為視線延長的路面交點。 |
| [分層](data/processed/layer_convergence.csv) 與 [RK4 驗證](data/processed/rk4_verification.csv) | 2 種方法 × 8 種垂直層數，保留 2 個漏判轉向案例。RK4 與獨立解析基準比較。 |

書面圖表在 `figures/`，投影版在 `figures/slides/`。百分比與誤差均由模擬數值取得。本研究採文獻參數與理想化模型，外場預測需量測當地溫度剖面、眼高與路況。
