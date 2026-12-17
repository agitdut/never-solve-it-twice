#!/usr/bin/env python3
"""Build presentation.pdf from the final demo scenes (no network, no Meko calls)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "video"))
from make_demo_video import scenes
imgs = [img.convert("RGB") for _, img, _ in scenes()]
imgs[0].save(Path(__file__).parent / "presentation.pdf", save_all=True,
             append_images=imgs[1:], resolution=150.0)
print(f"presentation.pdf {len(imgs)} slides")
