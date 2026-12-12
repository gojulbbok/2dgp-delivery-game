from math import sin, tau
from random import choice, sample

import pico2d.pico2d as pico
from pico2d import draw_rectangle
from city import ASSETS, BUILDING_FRONT_OFFSET, STREET_HEIGHT, WIDTH, overlaps
from markers import YELLOW_ARROW, draw_arrow


class Deliveries:
    payout = 1000
    reward_duration = 1.0
    cash_duration = 0.45

    def __init__(self, city, buildings, rider_size, count=5, *, start_bounds=None):
        self.total = count
        self.marker_time = 0.0
        self.rewards = []
        self.success_sound = None
        if pico.audio_on:
            try:
                self.success_sound = pico.load_wav(str(ASSETS / 'delivery_success.wav'))
                self.success_sound.set_volume(68)
            except OSError:
                print('배달 성공음을 불러오지 못해 음소거로 진행합니다.')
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

    @property
    def displayed_cash(self):
        # 실제 보상은 즉시 지급하고 HUD에서만 각 보상을 서서히 더한다.
        cash = self.earned
        for _, _, elapsed in self.rewards:
            remaining = max(0.0, 1 - elapsed / self.cash_duration)
            cash -= round(self.payout * remaining ** 2)
        return cash

    def advance_rewards(self, frame_time):
        # 시간 누적 오차 때문에 투명한 문구가 한 프레임 더 남지 않게 한다.
        self.rewards = [(x, y, elapsed + frame_time) for x, y, elapsed in self.rewards
                        if round(elapsed + frame_time, 9) < self.reward_duration]

    def update(self, rider_bounds, frame_time):
        self.advance_rewards(frame_time)
        self.marker_time = (self.marker_time + frame_time) % 1.4
        for box in self.remaining[:]:
            if overlaps(rider_bounds, box):
                self.remaining.remove(box)
                left, bottom, right, top = box
                x, y = (left + right) // 2, (bottom + top) // 2
                # 같은 거리의 이웃한 두 곳을 연달아 지나면 새 문구를 옆으로 띄운다.
                for prev_x, prev_y, _ in self.rewards:
                    if y == prev_y and abs(x - prev_x) < 108:
                        x = prev_x + (108 if x > prev_x else -108)
                self.rewards.append((x, y, 0.0))
                if self.success_sound:
                    self.success_sound.play()

    @property
    def pulse(self):
        return (1 + sin(tau * self.marker_time / 1.4)) / 2

    def draw_zones(self, *, opacity=1.0):
        alpha = round(255 * opacity)
        fill = round((45 + 45 * self.pulse) * opacity)
        for left, bottom, right, top in self.remaining:
            draw_rectangle(left, bottom, right, top, 255, 194, 52, fill, filled=True)
            # 밝은 이중 테두리로 도로와 목적지 경계를 구분한다.
            draw_rectangle(left - 1, bottom - 1, right + 1, top + 1, 39, 29, 20, alpha)
            draw_rectangle(left, bottom, right, top, 255, 229, 119, alpha)
            draw_rectangle(left + 1, bottom + 1, right - 1, top - 1, 219, 161, 42, alpha)

    def draw_arrows(self, *, opacity=1.0):
        gap = 4 + round(5 * self.pulse)
        for left, _, right, top in self.remaining:
            draw_arrow((left + right) / 2, top + gap, 1.15, YELLOW_ARROW, opacity=opacity)
