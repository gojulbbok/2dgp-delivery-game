from dataclasses import dataclass
from math import sin, tau
from random import choice, sample

import pico2d.pico2d as pico
from pico2d import draw_rectangle
from city import ASSETS, BUILDING_FRONT_OFFSET, STREET_HEIGHT, WIDTH, overlaps
from markers import YELLOW_ARROW, draw_arrow


DELIVERY_COUNT = 8


@dataclass
class Reward:
    x: int
    y: int
    amount: int
    fast: bool
    safe: bool
    elapsed: float = 0.0


class Deliveries:
    payout = 1000
    fast_limit = 5
    fast_bonus = 300
    safe_bonus = 200
    crash_fine = 150
    signal_fine = 100
    pedestrian_fine = 500
    reward_duration = 1.0
    cash_duration = 0.45

    def __init__(self, city, buildings, rider_size, count=DELIVERY_COUNT, *, start_bounds=None, audio=None):
        self.total = count
        self.marker_time = 0.0
        self.rewards = []
        self.last_delivery_time = 0.0
        self.accident_free = True
        self.fast_count = self.safe_count = 0
        self.crashes = self.signal_count = self.pedestrian_hits = 0
        self.last_fine = 0
        self.fine_time = 0.0
        self.audio = audio
        self.success_sound = None
        if self.audio is None and pico.audio_on:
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
    def breakdown(self):
        # HUD와 정산창이 같은 건수와 단가로 계산한다.
        return (
            ('BASE PAY', self.completed, self.payout),
            (f'FAST {self.fast_limit}S', self.fast_count, self.fast_bonus),
            ('NO CRASH', self.safe_count, self.safe_bonus),
            ('ROAD HIT', self.crashes, -self.crash_fine),
            ('SIGNAL', self.signal_count, -self.signal_fine),
            ('PEDESTRIAN', self.pedestrian_hits, -self.pedestrian_fine),
        )

    @property
    def earned(self):
        return sum(count * rate for _, count, rate in self.breakdown)

    def apply_penalties(self, rules, damaged):
        fine = 0
        if rules.signal_violation:
            self.signal_count += 1
            fine += self.signal_fine
        # 내구도가 실제로 줄어든 충돌만 한 번 계산한다.
        if damaged:
            self.accident_free = False
            if rules.violation == 'pedestrian_hit':
                self.pedestrian_hits += 1
                fine += self.pedestrian_fine
            else:
                self.crashes += 1
                fine += self.crash_fine
        if fine:
            self.last_fine = fine
            self.fine_time = 1.2

    @property
    def displayed_cash(self):
        # 실제 보상은 즉시 지급하고 HUD에서만 각 보상을 서서히 더한다.
        cash = self.earned
        for reward in self.rewards:
            remaining = max(0.0, 1 - reward.elapsed / self.cash_duration)
            cash -= round(reward.amount * remaining ** 2)
        return cash

    def advance_rewards(self, frame_time):
        self.fine_time = max(0, self.fine_time - frame_time)
        for reward in self.rewards:
            reward.elapsed += frame_time
        # 시간 누적 오차 때문에 투명한 문구가 한 프레임 더 남지 않게 한다.
        self.rewards = [r for r in self.rewards if round(r.elapsed, 9) < self.reward_duration]

    def update(self, rider_bounds, frame_time, elapsed_time):
        self.advance_rewards(frame_time)
        self.marker_time = (self.marker_time + frame_time) % 1.4
        for box in self.remaining[:]:
            if overlaps(rider_bounds, box):
                self.remaining.remove(box)
                left, bottom, right, top = box
                x, y = (left + right) // 2, (bottom + top) // 2
                # 같은 거리의 이웃한 두 곳을 연달아 지나면 새 문구를 옆으로 띄운다.
                for prev in self.rewards:
                    if y == prev.y and abs(x - prev.x) < 108:
                        x = prev.x + (108 if x > prev.x else -108)
                # 인트로를 제외한 스톱워치로 구간 시간을 잰다.
                fast = round(elapsed_time - self.last_delivery_time, 9) <= self.fast_limit
                safe = self.accident_free
                amount = self.payout
                if fast:
                    self.fast_count += 1
                    amount += self.fast_bonus
                if safe:
                    self.safe_count += 1
                    amount += self.safe_bonus
                self.rewards.append(Reward(x, y, amount, fast, safe))
                self.last_delivery_time = elapsed_time
                self.accident_free = True
                if self.audio is not None:
                    self.audio.play('delivery_success')
                elif self.success_sound:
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
