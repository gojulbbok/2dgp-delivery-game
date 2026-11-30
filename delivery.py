from math import sin, tau
from random import choice, sample

from pico2d import draw_rectangle
from city import BUILDING_FRONT_OFFSET, STREET_HEIGHT, WIDTH, overlaps
from markers import YELLOW_ARROW, draw_arrow


class Deliveries:
    payout = 1000

    def __init__(self, city, buildings, rider_size, count=5, *, start_bounds=None):
        self.total = count
        self.marker_time = 0.0
        by_street = {bottom: [] for bottom in city.street_bottoms}
        half = rider_size / 2
        for building in buildings:
            left, base, right, _ = building.box
            if left < 0 or right > WIDTH:
                continue
            curb = base - BUILDING_FRONT_OFFSET
            street_bottom = curb - STREET_HEIGHT
            if street_bottom not in by_street:
                continue
            x, y = round((left + right) / 2), curb - 16
            # 배달 목표와 도로 가운데에서 접근하는 공간을 함께 확인한다.
            approach = (x - half, street_bottom + STREET_HEIGHT / 2 - half,
                        x + half, y + half)
            box = (x - 14, y - 7, x + 14, y + 7)
            if start_bounds is not None and overlaps(box, start_bounds):
                continue
            if any(overlaps(box, obstacle) or overlaps(approach, obstacle)
                   for obstacle in city.obstacle_draw_boxes):
                continue
            by_street[street_bottom].append(box)

        groups = [boxes for boxes in by_street.values() if boxes]
        # 먼저 거리마다 한 곳씩 뽑고, 남은 자리는 전체 후보에서 채운다.
        self.remaining = [choice(boxes) for boxes in sample(groups, min(count, len(groups)))]
        available = [box for boxes in groups for box in boxes if box not in self.remaining]
        self.remaining.extend(sample(available, count - len(self.remaining)))

    @property
    def completed(self):
        return self.total - len(self.remaining)

    @property
    def earned(self):
        return self.completed * self.payout

    def update(self, rider_bounds, frame_time):
        self.marker_time = (self.marker_time + frame_time) % 1.4
        self.remaining[:] = [box for box in self.remaining if not overlaps(rider_bounds, box)]

    def draw(self, *, opacity=1.0):
        pulse = (1 + sin(tau * self.marker_time / 1.4)) / 2
        alpha = round(255 * opacity)
        for left, bottom, right, top in self.remaining:
            draw_rectangle(left, bottom, right, top, 255, 194, 52,
                           round((45 + 45 * pulse) * opacity), filled=True)
            # 밝은 이중 테두리로 도로와 목적지 경계를 구분한다.
            draw_rectangle(left - 1, bottom - 1, right + 1, top + 1, 39, 29, 20, alpha)
            draw_rectangle(left, bottom, right, top, 255, 229, 119, alpha)
            draw_rectangle(left + 1, bottom + 1, right - 1, top - 1, 219, 161, 42, alpha)
            draw_arrow((left + right) / 2, top + 4 + round(5 * pulse), 1.15, YELLOW_ARROW, opacity=opacity)
