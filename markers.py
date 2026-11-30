from pico2d import draw_rectangle
from city import WIDTH


ARROW_ROWS = (5, 5, 5, 5, 5, 5, 13, 11, 9, 7, 5, 3, 1)
BLUE_ARROW = ((162, 245, 249, 255), (51, 210, 231, 255))
YELLOW_ARROW = ((255, 238, 153, 255), (252, 194, 52, 255))


def arrow_height(scale):
    return round(2 * len(ARROW_ROWS) * scale)


def draw_arrow(x, tip_y, scale, colors, down=True, *, vertical_stretch=1.0, opacity=1.0):
    vertical_scale = scale * vertical_stretch
    margin = round((max(ARROW_ROWS) + 0.5) * scale)
    x = max(margin, min(WIDTH - margin, round(x)))
    bottom = tip_y if down else tip_y - arrow_height(vertical_scale)
    outline = (15, 25, 38, round(255 * opacity))
    colors = tuple((red, green, blue, round(alpha * opacity)) for red, green, blue, alpha in colors)
    for row, half_width in enumerate(ARROW_ROWS):
        step = len(ARROW_ROWS) - 1 - row if down else row
        row_bottom = bottom + round(step * 2 * vertical_scale)
        row_top = bottom + round((step + 1) * 2 * vertical_scale)
        outer = round((half_width + 0.5) * scale)
        draw_rectangle(x - outer, row_bottom, x + outer, row_top, *outline, filled=True)
        if 0 < row < len(ARROW_ROWS) - 1:
            inner = min(half_width - 1, ARROW_ROWS[row - 1], ARROW_ROWS[row + 1])
            inner = round((inner + 0.5) * scale)
            color = colors[0] if row < 5 else colors[1]
            draw_rectangle(x - inner, row_bottom, x + inner, row_top, *color, filled=True)
