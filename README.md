# Arrow Cursor Designer

A custom mouse cursor, and the browser tool built to design it.

The cursor started as a low-resolution `.cur` file and ended up as a clean,
multi-resolution pointer with matched corner curves, a white keyline and a
subtle shadow. The tool in `index.html` is what shaped it — and it stays useful,
because it exports the same geometry the build scripts use.

![The cursor on light, grey and dark backgrounds](previews/06-border-on-backgrounds.png)

## What's here

| Path | |
|---|---|
| `index.html` | The designer. One self-contained file — no build step, no dependencies. Open it and it works offline. |
| `cursors/` | The finished cursor: multi-resolution `.cur`, plus SVG and PNG exports. |
| `src/` | The Python that generates the release files. |
| `previews/` | Stages of the design, in order. |

## The cursor

`cursors/arrow-cursor.cur` carries **16, 20, 24, 32, 48, 64, 128 and 256px**
frames so it stays sharp at any DPI scaling, with the hotspot on the tip of the
nose in every frame.

Colour is `#C10101` with a white keyline. `arrow-cursor-no-shadow.cur` is the
same shape without the drop shadow.

**To use it on Windows:** Settings → Bluetooth & devices → Mouse → Additional
mouse settings → Pointers → Browse, and pick the `.cur`.

`.cur` is a Windows format. On the web, use the PNG or SVG:

```css
.custom-cursor {
  cursor: image-set(
    url("cursors/arrow-cursor-256.png") 1x,
    url("cursors/arrow-cursor-512.png") 2x
  ) 4 4, auto;
}
```

## Designing your own

Open `index.html`. The panels are:

- **Shape** — the traced outline with a corner-curve slider, or a parametric
  dart driven by tilt/length/width sliders
- **Colour** — main fill, optional two-tone facet
- **Depth** — drop shadow, and a gradient fill
- **Border** — width and colour of the keyline
- **Shine** — a gloss streak with position, thickness and blur
- **Reference layer** — drop in an image and trace over it
- **Trace points** — click along a shape to record coordinates and build an SVG

The **playground** at the bottom turns your actual pointer into the current
design, so you can try it against buttons, text and colour swatches before
committing.

Export gives you PNG and SVG. For the `.cur`, copy the recipe the tool prints
and feed the values to `src/final_render.py`.

## Three problems worth knowing about

These were real bugs, and each one is the reason a piece of the code looks the
way it does.

**Corners that wouldn't match.** Filleting the traced points gave the top a
tighter curve than the two ends. The corners aren't single vertices — each is a
cluster of clicked points, and the fillet radius gets clamped by the short gaps
between them. `corners.py` rebuilds true corners by intersecting the long edges,
then applies constant-radius tangent arcs. Every corner now gets an identical
curve. R=24 is the largest radius that stays even; past that the sharper ends
run out of edge length.

**A kink in the border.** Drawing the keyline as one thick stroke self-intersects
at the concave notch and leaves a visible notch in the outline. The fix is a
proper outward dilation — a band along each edge plus a disc at each vertex.

**A border that vanished when small.** At 16px an 8-unit border works out to half
a device pixel, so it rendered as a pale haze instead of white: zero solid white
pixels. Small frames now thicken the border just enough to hold one solid pixel
(`eff_border` in `src/final_render.py`).

## Regenerating

Needs Python with Pillow.

```bash
pip install Pillow
python -c "from src.final_render import *; build_cur_multi('out.cur', [16,20,24,32,48,64,128,256])"
```

Every release file is verified by round-tripping the `.cur` back through a
parser and diffing the SVG against the raster.
