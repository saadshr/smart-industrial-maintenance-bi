"""Render the three-page native Power BI PDF export as lossless 4K PNGs.

Requires existing Pillow, pypdf and Poppler (pdftoppm) installations.
Export the professional report through Power BI Desktop > Export > PDF first.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
PAGES = (
    ("Executive Overview", "01-executive-overview"),
    ("Equipment Diagnostics", "02-equipment-diagnostics"),
    ("Incidents & Temporal Analysis", "03-incidents-temporal-analysis"),
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--renderer", default=shutil.which("pdftoppm"))
    parser.add_argument("--output-dir", type=Path, default=ROOT / "screenshots")
    args = parser.parse_args()
    if not args.renderer:
        parser.error("Supply --renderer with the path to an existing pdftoppm executable.")
    reader = PdfReader(args.pdf)
    if len(reader.pages) != len(PAGES):
        parser.error("Expected the professional report's three-page PDF export.")
    for page, (title, _) in zip(reader.pages, PAGES):
        if title not in (page.extract_text() or ""):
            parser.error(f"Unexpected page order: missing {title!r}.")
        if abs(float(page.mediabox.width) - 1476) > 0.1 or abs(float(page.mediabox.height) - 846) > 0.1:
            parser.error("Expected a 1476 x 846 pt export with 18 pt margins; inspect this export before cropping.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    # 192 dpi renders the native 1440 x 810 pt canvas at 3840 x 2160.
    # The 18 pt export margins become 48 px on every side.
    with tempfile.TemporaryDirectory(dir=args.output_dir) as temporary:
        rendered = []
        for number, (_, stem) in enumerate(PAGES, start=1):
            prefix = Path(temporary) / stem
            subprocess.run(
                [args.renderer, "-f", str(number), "-l", str(number), "-singlefile",
                 "-png", "-r", "192", "-x", "48", "-y", "48", "-W", "3840", "-H", "2160",
                 str(args.pdf.resolve()), str(prefix)],
                check=True,
            )
            png = prefix.with_suffix(".png")
            with Image.open(png) as image:
                image.load()
                if image.size != (3840, 2160) or image.format != "PNG":
                    raise ValueError(f"Invalid rendered image: {png.name}")
            rendered.append(png)
        # Validate every page before replacing any published screenshot.
        for png in rendered:
            destination = args.output_dir / png.name
            png.replace(destination)
            print(f"{destination.name}: 3840 x 2160, native PDF render")


if __name__ == "__main__":
    main()
