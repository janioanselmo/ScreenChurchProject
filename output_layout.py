"""Sizes of the projection parts for a given output."""

from __future__ import annotations


def fit_sizes(sizes, output_width: int, output_height: int):
    """Scale the parts to fill the output, keeping their proportions.

    The widths always add up to the output width (rounding is spread over the
    edges) and the tallest part gets the full height.
    """
    sizes = [(max(1.0, float(w)), max(1.0, float(h))) for w, h in sizes]
    if not sizes or output_width <= 0 or output_height <= 0:
        return [(int(w), int(h)) for w, h in sizes]
    total = sum(w for w, _ in sizes)
    tallest = max(h for _, h in sizes)
    fitted, left, used = [], 0, 0.0
    for width, height in sizes:
        used += width
        right = round(used * output_width / total)
        fitted.append((max(1, right - left), max(1, round(height * output_height / tallest))))
        left = right
    return fitted


def sizes_with_new_part(sizes, output_width: int, minimum: int, fill: bool):
    """Sizes after adding a part; None when there is no room for it.

    With ``fill`` the result is later fitted to the output, so the new part only
    needs an average width. Otherwise it takes the free width or, without free
    width, half of the last part.
    """
    sizes = list(sizes)
    height = max(h for _, h in sizes)
    if fill:
        return sizes + [(max(1, round(sum(w for w, _ in sizes) / len(sizes))), height)]
    free = output_width - sum(w for w, _ in sizes)
    if free >= minimum:
        return sizes + [(free, height)]
    last_width, last_height = sizes[-1]
    half = last_width // 2
    if half < minimum:
        return None
    return sizes[:-1] + [(last_width - half, last_height), (half, last_height)]
