# Cutest Puppy (`cutest-puppy-20261206`)

[![Competition Badge](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8.svg)](https://make.fun/c/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![Rank Badge](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/BeastOrange/cutest-puppy-20261206/rank.svg)](https://make.fun/c/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![Reward Badge](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/BeastOrange/cutest-puppy-20261206/reward.svg)](https://make.fun/c/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)

A procedural 1024×1024 cartoon puppy illustration rendered in Python with Pillow (`draw_puppy.py`) and delivered to `/output/entry.png` via standard-library-only `main.py`.

## Files

- `draw_puppy.py` — Procedurally draws the puppy at 2× supersampled resolution (`2048×2048`) using smooth Catmull-Rom curves, Bezier strokes, soft alpha-masked shading, glossy eyes with catchlights, floppy ears, rosy blush cheeks, teal collar with golden heart tag, and a warm pastel cream bokeh background, then downsamples to `1024×1024` `entry.png`.
- `entry.png` — Pre-rendered `1024×1024` PNG entry.
- `main.py` — Standard-library-only runner that copies `entry.png` to `/output/entry.png` (with a `./output/entry.png` fallback).
