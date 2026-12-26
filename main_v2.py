"""Reproduce the research edition without changing the v1 deliverables."""

import argparse
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from main import ROOT, csv_output
from src.research import experiments
from src.research_charts import build_charts, risk_summary
from src.research_report import write_report
from src.research_slides import write_slides


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources-only", action="store_true", help="Generate everything except the compiled PDF")
    args = parser.parse_args()
    database = ROOT / "data/processed/v2"
    charts = ROOT / "figures/v2"
    report = ROOT / "docs/report/v2"
    slides = ROOT / "docs/slides/v2"
    build = ROOT / "build"
    for folder in (database, slides, build):
        folder.mkdir(parents=True, exist_ok=True)
    data, baseline = experiments(ROOT)
    for name, (header, rows) in data.items():
        csv_output(database, name + ".csv", header, rows)
    csv_output(database, "layer_summary.csv",
               "method layers missed_turn_count false_turn_count success_count median_range_error_m p95_range_error_m",
               risk_summary(data))
    build_charts(charts, data, baseline)
    write_report(report, charts, data, baseline)
    write_slides(slides / "海市蜃樓_研究簡報_v2.01_20261226_REVIEW.pptx", charts, data, baseline)
    if not args.sources_only:
        with TemporaryDirectory(prefix="mirage-research-", dir=build) as staging:
            with ZipFile(report / "overleaf_upload_v2.zip") as zip_file:
                zip_file.extractall(staging)
            subprocess.run(["tectonic", "--untrusted", "--keep-logs", "main.tex"], check=True, cwd=staging)
            shutil.copyfile(Path(staging) / "main.log", build / "research-v2-tex.log")
            shutil.copyfile(Path(staging) / "main.pdf", report / "海市蜃樓_研究報告_v2.01_20261226_REVIEW.pdf")
    print("Research edition: 14,160 visibility cells, 68 inverse profiles, 256 layer cases, 90 distance cases.")


if __name__ == "__main__":
    main()
