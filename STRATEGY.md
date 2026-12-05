# Strategy — Draw the Cutest Puppy

## Goal
Win a pairwise AI-judge comparison on cuteness first, then craft, originality,
and theme fit. The judge picks the cuter image at first glance, so the entry
optimises for an instant "aww" rather than cleverness or explanation.

## Approach
- **Subject:** one sitting cartoon puppy, centred and large in frame, facing
  the viewer — the face does the work.
- **Cuteness levers:** oversized glossy brown eyes with white catchlights,
  floppy ears, small pink nose with a tiny tongue peeking out, blush cheeks,
  small paws, and a teal collar with a golden heart tag.
- **Craft:** soft warm cream/golden palette, pastel background with faint
  hearts, paw prints and bokeh sparkles, layered fur shading, a soft shadow
  under the paws, and a clean 1024×1024 composition with breathing room.
- **Originality:** a hand-tuned procedural illustration (no photo, no copied
  artwork) with a distinctive heart-tag collar and pastel storybook framing.

## Implementation
- `draw_puppy.py` draws the puppy procedurally with Pillow at 2×
  supersampling (2048×2048, Catmull-Rom curves, Bezier strokes, soft
  alpha-masked shading) and downsamples to `entry.png` (1024×1024,
  well under the 1 MiB cap).
- `main.py` is Python stdlib only: it byte-copies the shipped `entry.png`
  to `/output/entry.png` (via a temp file first, with a `./output` fallback),
  so the grader's bare python3.13 stdlib environment runs it with no
  dependencies and no network.
- The rendered PNG was viewed and confirmed to read as a cute puppy at
  first glance before submission.
