"""Build the HR app (PWA) icons and iOS splash screens from the vector mark.

Usage: python3 scripts/make_icons.py docs/brand/mark.svg inkasakti_theme/public/hrms
Needs rsvg-convert (librsvg) and Pillow. Run again whenever the mark changes.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

NIGHT = (0x16, 0x15, 0x0F)  # --ik-night
ICONS = {"icon-192.png": 192, "icon-512.png": 512, "apple-180.png": 180, "favicon-196.png": 196}
SPLASH = [
	"640-1136", "750-1334", "828-1792", "1125-2436", "1136-640", "1170-2532", "1179-2556", "1242-2208", "1242-2688",
	"1284-2778", "1290-2796", "1334-750", "1536-2048", "1620-2160", "1668-2224", "1668-2388", "1792-828", "2048-1536",
	"2048-2732", "2160-1620", "2208-1242", "2224-1668", "2388-1668", "2436-1125", "2532-1170", "2556-1179", "2688-1242",
	"2732-2048", "2778-1284", "2796-1290",
]
ICON_MARK = 0.62    # mark height in a square icon; stays inside the 80% maskable safe zone
SPLASH_MARK = 0.28  # mark height as a share of the splash screen's short side


def render_mark(svg: Path, height: int) -> Image.Image:
	with tempfile.NamedTemporaryFile(suffix=".png") as tmp:
		subprocess.run(["rsvg-convert", "-h", str(height), str(svg), "-o", tmp.name], check=True)
		return Image.open(tmp.name).convert("RGBA").copy()


def compose(svg: Path, width: int, height: int, mark_height: int) -> Image.Image:
	canvas = Image.new("RGBA", (width, height), NIGHT + (255,))
	mark = render_mark(svg, mark_height)
	canvas.alpha_composite(mark, ((width - mark.width) // 2, (height - mark.height) // 2))
	return canvas.convert("RGB")


def main(mark_svg: Path, out_dir: Path) -> list[Path]:
	out_dir.mkdir(parents=True, exist_ok=True)
	written = []
	for name, size in ICONS.items():
		path = out_dir / name
		compose(mark_svg, size, size, round(size * ICON_MARK)).save(path, optimize=True)
		written.append(path)
	for wh in SPLASH:
		w, h = map(int, wh.split("-"))
		path = out_dir / f"apple-splash-{wh}.jpg"
		compose(mark_svg, w, h, round(min(w, h) * SPLASH_MARK)).save(path, quality=88, optimize=True)
		written.append(path)
	return written


if __name__ == "__main__":
	if len(sys.argv) != 3:
		sys.exit(__doc__)
	for p in main(Path(sys.argv[1]), Path(sys.argv[2])):
		print(p)
