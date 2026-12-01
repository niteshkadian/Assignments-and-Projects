"""Generate crisp terminal-window PNG screenshots of real CLI & pytest outputs."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SCREENSHOTS_DIR = ROOT / "outputs" / "screenshots"
TRACES_DIR = ROOT / "outputs" / "traces"


def _load_mono_font(size: int = 14) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Menlo.ttc",
        "/System/Library/Fonts/SFNSMono.ttf",
        "/Library/Fonts/Courier New.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def render_terminal_png(title: str, command: str, output_text: str, out_path: Path) -> None:
    lines = [f"$ {command}", ""] + output_text.rstrip().splitlines()
    if len(lines) > 62:
        lines = lines[:60] + ["... (output truncated for screenshot; full trace saved in outputs/traces/)"]

    font = _load_mono_font(14)
    title_font = _load_mono_font(13)

    # Measure max line width
    dummy_img = Image.new("RGB", (10, 10))
    dummy_draw = ImageDraw.Draw(dummy_img)
    line_heights = 20
    max_w = max(int(dummy_draw.textlength(line, font=font)) for line in lines)

    pad_x = 24
    pad_y = 20
    header_h = 36
    img_w = max(860, max_w + pad_x * 2)
    img_h = header_h + pad_y * 2 + len(lines) * line_heights

    img = Image.new("RGB", (img_w, img_h), color=(22, 27, 34))
    draw = ImageDraw.Draw(img)

    # Window title bar
    draw.rectangle([(0, 0), (img_w, header_h)], fill=(33, 38, 45))
    draw.ellipse([(14, 12), (26, 24)], fill=(255, 95, 86))
    draw.ellipse([(34, 12), (46, 24)], fill=(255, 189, 46))
    draw.ellipse([(54, 12), (66, 24)], fill=(39, 201, 63))
    draw.text((84, 10), title, font=title_font, fill=(201, 209, 217))

    # Terminal text
    y = header_h + pad_y
    for idx, line in enumerate(lines):
        if idx == 0:
            color = (121, 192, 255)
        elif "PASSED" in line or "100.00% utilized" in line:
            color = (86, 211, 100)
        elif line.startswith("---") or line.startswith("==="):
            color = (210, 168, 255)
        else:
            color = (230, 237, 243)
        draw.text((pad_x, y), line, font=font, fill=color)
        y += line_heights

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def run_capture(cmd: list[str]) -> str:
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True)
    return proc.stdout


def main() -> None:
    py = sys.executable
    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

    captures = [
        (
            "01_pytest_verification.png",
            "Mini-Courier Planner — Pytest Verification Suite",
            "pytest -v",
            [py, "-m", "pytest", "-v"],
            "pytest_output.txt",
        ),
        (
            "02_small_sample_dp_trace.png",
            "Phase 2 & 3 — Small Sample with 0/1 Knapsack DP Table",
            "python main.py --dataset datasets/small_sample.json --show-dp-table --compare-tsp",
            [py, "main.py", "--dataset", "datasets/small_sample.json", "--show-dp-table", "--compare-tsp"],
            "small_sample_trace.txt",
        ),
        (
            "03_medium_city_trace.png",
            "Phase 3 & 4 — Medium Gurugram City Route & TSP Comparison",
            "python main.py --dataset datasets/medium_city.json --compare-tsp",
            [py, "main.py", "--dataset", "datasets/medium_city.json", "--compare-tsp"],
            "medium_city_trace.txt",
        ),
        (
            "04_large_stress_trace.png",
            "Phase 4 — Large Stress Dataset (60 Nodes, 200 Parcels)",
            "python main.py --dataset datasets/large_stress.json --2opt",
            [py, "main.py", "--dataset", "datasets/large_stress.json", "--2opt"],
            "large_stress_trace.txt",
        ),
    ]

    for png_name, title, display_cmd, cmd, trace_name in captures:
        out = run_capture(cmd)
        (TRACES_DIR / trace_name).write_text(out, encoding="utf-8")
        render_terminal_png(title, display_cmd, out, SCREENSHOTS_DIR / png_name)
        print(f"Saved {png_name} and {trace_name}")


if __name__ == "__main__":
    main()
