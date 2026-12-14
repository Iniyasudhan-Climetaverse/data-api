"""
Copies the look of the client's mockup into the frontend, as normal files:

    frontend/src/assets/fonts/roboto-300.woff2 ... roboto-700.woff2   (Roboto font)
    frontend/src/assets/norc-logo.png                                (logo in the top bar)
    frontend/src/styles/norc.css                                     (all the mockup's styles)

The mockup keeps these inside one big HTML file (as base64 text). Run this again only
if the client sends a new version of the mockup:

    python tools/extract_mockup_assets.py "path/to/NORC-DVC-automation-mock-UI.html"
"""
from __future__ import annotations

import base64
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_SRC = ROOT / "frontend" / "src"


def main(mockup_path: str) -> None:
    html = Path(mockup_path).read_text(encoding="utf-8")

    # 1. the <style> block
    style = re.search(r"<style>(.*?)</style>", html, re.S).group(1)

    # 2. fonts: every @font-face with a base64 woff2 -> a file, and the rule points to that file
    fonts_dir = FRONTEND_SRC / "assets" / "fonts"
    fonts_dir.mkdir(parents=True, exist_ok=True)

    def save_font(match: re.Match) -> str:
        weight, data = match.group(1), match.group(2)
        (fonts_dir / f"roboto-{weight}.woff2").write_bytes(base64.b64decode(data))
        return (f"@font-face {{ font-family: Roboto; font-weight: {weight}; font-display: swap; "
                f"src: url(../assets/fonts/roboto-{weight}.woff2) format('woff2'); }}")

    style = re.sub(
        r"@font-face \{ font-family: Roboto; font-weight: (\d+); font-display: swap; "
        r"src: url\(data:font/woff2;base64,([A-Za-z0-9+/=]+)\)[^}]*\}",
        save_font, style)

    styles_dir = FRONTEND_SRC / "styles"
    styles_dir.mkdir(parents=True, exist_ok=True)
    header = ("/* The client's mockup styles, copied by tools/extract_mockup_assets.py.\n"
              "   Do not edit by hand: our own additions go in app.css. */\n")
    (styles_dir / "norc.css").write_text(header + style.strip() + "\n", encoding="utf-8")

    # 3. the logo (window.ASSETS.logoWhite in the mockup)
    logo = re.search(r'"logoWhite":"data:image/png;base64,([A-Za-z0-9+/=]+)"', html).group(1)
    (FRONTEND_SRC / "assets" / "norc-logo.png").write_bytes(base64.b64decode(logo))

    print("fonts:", sorted(p.name for p in fonts_dir.glob("*.woff2")))
    print("styles:", (styles_dir / "norc.css").stat().st_size, "bytes")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
