"""Generate the ATLAS master application icon.

The icon is a stylised globe — the offline-first content platform — drawn on
the ATLAS midnight background. The output is a single flat-colour PNG that
``npx tauri icon`` expands into the platform icon set.

Run from the repository root:

    python desktop/src-tauri/icons/make_source_icon.py
"""

from __future__ import annotations

import pathlib

from PIL import Image, ImageDraw

SIZE = 1024
SUPERSAMPLE = 4

BACKGROUND = (11, 18, 32, 255)
GLOBE = (56, 189, 248, 255)
GLOBE_SOFT = (125, 211, 252, 255)
ACCENT = (251, 191, 36, 255)

OUTPUT = pathlib.Path(__file__).with_name("source.png")


def draw() -> Image.Image:
    """Draw the master icon at the supersampled resolution."""
    canvas = SIZE * SUPERSAMPLE
    image = Image.new("RGBA", (canvas, canvas), BACKGROUND)
    draw = ImageDraw.Draw(image)

    centre = canvas // 2
    radius = canvas * 0.32

    # The globe itself.
    draw.ellipse(
        (centre - radius, centre - radius, centre + radius, centre + radius),
        outline=GLOBE,
        width=canvas // 42,
    )

    # The equator.
    draw.arc(
        (
            centre - radius,
            centre - radius * 0.42,
            centre + radius,
            centre + radius * 0.42,
        ),
        start=0,
        end=360,
        fill=GLOBE_SOFT,
        width=canvas // 56,
    )
    draw.arc(
        (
            centre - radius,
            centre - radius * 0.42,
            centre + radius,
            centre + radius * 0.42,
        ),
        start=180,
        end=360,
        fill=GLOBE_SOFT,
        width=canvas // 56,
    )

    # Two meridians.
    for offset in (0.52, -0.52):
        span = radius * (1 - offset * offset) ** 0.5
        draw.arc(
            (
                centre - span,
                centre - radius,
                centre + span,
                centre + radius,
            ),
            start=0,
            end=360,
            fill=GLOBE_SOFT,
            width=canvas // 56,
        )

    # The north marker.
    marker = canvas * 0.045
    draw.ellipse(
        (
            centre - marker,
            centre - radius - marker,
            centre + marker,
            centre - radius + marker,
        ),
        fill=ACCENT,
    )

    return image.resize((SIZE, SIZE), Image.LANCZOS)


def main() -> None:
    """Write the master icon to disk."""
    image = draw()
    # The icon uses four flat colours, so an eight-bit palette keeps the file
    # small without any visible loss.
    image = image.quantize(colors=64, method=Image.FASTOCTREE).convert("RGBA")
    image.save(OUTPUT, format="PNG", optimize=True)
    print(f"wrote {OUTPUT} ({OUTPUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
