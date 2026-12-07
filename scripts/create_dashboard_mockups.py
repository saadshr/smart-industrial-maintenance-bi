"""Wrap dashboard screenshots in a high-resolution presentation window.

Run from any directory with Python and Pillow installed. The default input and
output directories are the repository's screenshots/ and mockups/ folders.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
PAGE_TITLES = {
    "01-executive-overview": "Executive Overview",
    "02-equipment-diagnostics": "Equipment Diagnostics",
    "03-incidents-temporal-analysis": "Incidents & Temporal Analysis",
}


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=PROJECT_ROOT / "screenshots")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "mockups")
    parser.add_argument("--scale", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--padding", type=int, default=96, help="Outer padding before scaling, in pixels.")
    parser.add_argument("--radius", type=int, default=18, help="Window corner radius before scaling, in pixels.")
    arguments = parser.parse_args()
    if arguments.padding < 48:
        parser.error("--padding must be at least 48 to leave room for the shadow.")
    if not 0 <= arguments.radius <= 32:
        parser.error("--radius must be between 0 and 32.")
    if arguments.input_dir.resolve() == arguments.output_dir.resolve():
        parser.error("Input and output directories must be different.")
    return arguments


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        Path("C:/Windows/Fonts") / ("segoeuib.ttf" if bold else "segoeui.ttf"),
        Path("/usr/share/fonts/truetype/dejavu") / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default(size=size)


def gradient_background(size: tuple[int, int]) -> Image.Image:
    """Render a smooth diagonal steel-blue gradient at the final canvas size."""
    top_left = (235, 241, 249)
    bottom_right = (198, 215, 236)
    sample_size = 256
    sample = Image.new("RGB", (sample_size, sample_size))
    pixels = []
    for y in range(sample_size):
        for x in range(sample_size):
            weight = (0.58 * x + 0.42 * y) / (sample_size - 1)
            pixels.append(tuple(round(start + (end - start) * weight) for start, end in zip(top_left, bottom_right)))
    sample.putdata(pixels)
    return sample.resize(size, Image.Resampling.BICUBIC).convert("RGBA")


def fit_title(draw: ImageDraw.ImageDraw, title: str, max_width: int, font: ImageFont.ImageFont) -> str:
    if draw.textlength(title, font=font) <= max_width:
        return title
    while title and draw.textlength(title + "…", font=font) > max_width:
        title = title[:-1]
    return title.rstrip() + "…"


def render_mockup(source: Path, destination: Path, scale: int, padding: int, radius: int) -> tuple[int, int]:
    with Image.open(source) as original:
        screenshot = ImageOps.exif_transpose(original).convert("RGBA")
    if min(screenshot.size) < 120:
        raise ValueError(f"Screenshot is too small for a readable window frame: {source.name}")

    content_width, content_height = (dimension * scale for dimension in screenshot.size)
    header_height = 56 * scale
    frame_width = content_width
    frame_height = content_height + header_height
    outer_padding = padding * scale
    canvas_size = (frame_width + 2 * outer_padding, frame_height + 2 * outer_padding)
    canvas = gradient_background(canvas_size)
    bounds = (outer_padding, outer_padding, outer_padding + frame_width - 1, outer_padding + frame_height - 1)

    shadow = Image.new("RGBA", canvas_size)
    shadow_draw = ImageDraw.Draw(shadow)
    shadow_draw.rounded_rectangle(
        (bounds[0], bounds[1] + 14 * scale, bounds[2], bounds[3] + 14 * scale),
        radius=radius * scale,
        fill=(20, 40, 63, 48),
    )
    canvas = Image.alpha_composite(canvas, shadow.filter(ImageFilter.GaussianBlur(22 * scale)))

    frame = Image.new("RGBA", (frame_width, frame_height), "white")
    draw = ImageDraw.Draw(frame)
    draw.rectangle((0, 0, frame_width, header_height), fill="#FAFCFF")
    draw.line((0, header_height - 1, frame_width, header_height - 1), fill="#DCE5EF", width=scale)
    for index, fill in enumerate(["#E99A98", "#E7C176", "#85B8A2"]):
        center_x = (24 + index * 20) * scale
        center_y = 28 * scale
        dot_radius = 5 * scale
        draw.ellipse((center_x - dot_radius, center_y - dot_radius, center_x + dot_radius, center_y + dot_radius), fill=fill)

    title_font = load_font(14 * scale, bold=True)
    title = PAGE_TITLES.get(source.stem, source.stem.replace("_", " ").replace("-", " ").title())
    compact_header = frame_width < 360 * scale
    title_margin = 96 if compact_header else 240
    title = fit_title(draw, title, max(1, frame_width - title_margin * scale), title_font)
    title_width = draw.textlength(title, font=title_font)
    text_box = draw.textbbox((0, 0), title, font=title_font)
    title_x = 80 * scale if compact_header else (frame_width - title_width) / 2
    draw.text((title_x, (header_height - (text_box[3] - text_box[1])) / 2 - text_box[1]),
              title, font=title_font, fill="#263445")
    if not compact_header:
        brand_font = load_font(11 * scale)
        draw.text((frame_width - 84 * scale, 20 * scale), "POWER BI", font=brand_font, fill="#64758B")

    if scale != 1:
        screenshot = screenshot.resize((content_width, content_height), Image.Resampling.LANCZOS)
    frame.alpha_composite(screenshot, (0, header_height))
    mask = Image.new("L", frame.size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, frame_width - 1, frame_height - 1), radius=radius * scale, fill=255)
    canvas.paste(frame, (outer_padding, outer_padding), mask)
    ImageDraw.Draw(canvas).rounded_rectangle(bounds, radius=radius * scale, outline=(190, 204, 222, 255), width=scale)

    temporary = destination.with_suffix(".png.tmp")
    canvas.convert("RGB").save(temporary, format="PNG", optimize=True, dpi=(144, 144))
    temporary.replace(destination)
    return canvas.size


def main() -> None:
    arguments = parse_arguments()
    if not arguments.input_dir.is_dir():
        raise SystemExit(f"Screenshot directory does not exist: {arguments.input_dir}")
    screenshots = sorted(path for path in arguments.input_dir.iterdir()
                         if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS)
    if not screenshots:
        raise SystemExit(f"No supported screenshots found in {arguments.input_dir}")
    output_names = [path.stem.casefold() + ".png" for path in screenshots]
    if len(output_names) != len(set(output_names)):
        raise SystemExit("Screenshots must have distinct filenames before their extension.")
    arguments.output_dir.mkdir(parents=True, exist_ok=True)
    for source in screenshots:
        destination = arguments.output_dir / (source.stem + ".png")
        width, height = render_mockup(source, destination, arguments.scale, arguments.padding, arguments.radius)
        print(f"{source.name} -> {destination.name} ({width} x {height}, {arguments.scale}x PNG)")


if __name__ == "__main__":
    main()
