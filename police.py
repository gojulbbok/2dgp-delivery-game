from heapq import heappop, heappush
from math import hypot

from pico2d import draw_rectangle
from city import AVENUE_LEFTS, AVENUE_WIDTH, HEIGHT, STREET_CAR_HEIGHT, STREET_HEIGHT, STREET_LANE_OFFSET, WIDTH
from traffic import Car, POLICE


class PursuitRoads:
    def __init__(self, city):
        self.edges = {}
        avenue_lanes = [(left + offset, direction) for left in AVENUE_LEFTS
                        for offset, direction in ((25, -1), (65, 1))]
        street_lanes = [(bottom + offset, direction) for bottom in city.street_bottoms
                        for offset, direction in ((STREET_LANE_OFFSET, 1),
                                                  (STREET_HEIGHT - STREET_LANE_OFFSET, -1))]
        columns = [x for x, _ in avenue_lanes]
        rows = [y for y, _ in street_lanes]
        for x, direction in avenue_lanes:
            self.connect([(x, y) for y in (15, *rows, HEIGHT - 15)], direction)
        for y, direction in street_lanes:
            self.connect([(x, y) for x in (15, *columns, WIDTH - 15)], direction)
        # 막다른 화면 가장자리에서는 같은 도로의 반대 차선으로 돌아갈 수 있다.
        for left in AVENUE_LEFTS:
            self.connect([(left + 25, 15), (left + 65, 15)], 1)
            self.connect([(left + 25, HEIGHT - 15), (left + 65, HEIGHT - 15)], -1)
        for bottom in city.street_bottoms:
            low = bottom + STREET_LANE_OFFSET
            high = bottom + STREET_HEIGHT - STREET_LANE_OFFSET
            self.connect([(15, low), (15, high)], -1)
            self.connect([(WIDTH - 15, low), (WIDTH - 15, high)], 1)

    def connect(self, nodes, direction):
        if direction < 0:
            nodes.reverse()
        for first, second in zip(nodes, nodes[1:]):
            self.edges.setdefault(first, []).append(second)
            self.edges.setdefault(second, [])

    def next_waypoint(self, car, target):
        start = (car.x, car.lane) if car.horizontal else (car.lane, car.y)
        axis = 0 if car.horizontal else 1
        if start in self.edges:
            entry = self.edges[start]
        else:
            ahead = [p for p in self.edges if p[1 - axis] == start[1 - axis]
                     and (p[axis] - start[axis]) * car.direction > 0]
            if not ahead:
                return None
            entry = [min(ahead, key=lambda p: abs(p[axis] - start[axis]))]

        def distance(a, b):
            return abs(a[0] - b[0]) + abs(a[1] - b[1])

        costs = {start: 0}
        queue = [(0, start, start)]
        best_cost = float('inf')
        best_waypoint = None
        while queue:
            cost, point, first = heappop(queue)
            if cost != costs[point]:
                continue
            for end in entry if point == start else self.edges[point]:
                if point[0] == end[0]:
                    goal = (point[0], max(min(point[1], end[1]), min(target[1], max(point[1], end[1]))))
                else:
                    goal = (max(min(point[0], end[0]), min(target[0], max(point[0], end[0]))), point[1])
                # 목표에 가까운 차선을 우선하되 실제 이동 거리도 고려한다.
                score = cost + distance(point, goal) + 6 * distance(goal, target)
                if score < best_cost:
                    best_cost = score
                    best_waypoint = goal if point == start else first
                next_cost = cost + distance(point, end)
                if next_cost < costs.get(end, float('inf')):
                    costs[end] = next_cost
                    heappush(queue, (next_cost, end, end if point == start else first))
        return best_waypoint


class PoliceCar(Car):
    trigger = 80
    response_radius = 320
    pursuit_speed = 220

    def __init__(self, x, direction, y, roads, **kwargs):
        super().__init__(x, direction, y, model=POLICE, **kwargs)
        self.roads = roads
        self.patrol_speed = self.speed
        self.pursuing = False
        self.target = None
        self.waypoint = None
        self.replan_time = 0.0
        self.flash_time = 0.0

    def respond(self, player, crime):
        nearby = hypot(self.x - player.x, self.y - player.y) <= self.response_radius
        pursuit = crime >= self.trigger and (nearby or self.pursuing)
        if pursuit != self.pursuing:
            self.pursuing = pursuit
            self.waypoint = None
            self.replan_time = 0.0
            self.flash_time = 0.0
        self.target = (player.x, player.y) if pursuit else None
        self.speed = self.pursuit_speed if pursuit else self.patrol_speed

    def update(self, frame_time):
        if not self.pursuing:
            if not self.restore_patrol_lane(frame_time):
                super().update(frame_time)
            return
        self.flash_time += frame_time
        self.replan_time -= frame_time
        if self.waypoint is None or self.replan_time <= 0:
            self.waypoint = self.roads.next_waypoint(self, self.target)
            self.replan_time = 0.25
        if self.waypoint is None:
            self.advance(frame_time, ignore_signals=True)
            return

        x, y = self.waypoint
        nominal_x, nominal_y = (self.x, self.lane) if self.horizontal else (self.lane, self.y)
        horizontal = y == nominal_y
        destination = x if horizontal else y
        current = nominal_x if horizontal else nominal_y
        if destination == current:
            return
        direction = 1 if destination > current else -1
        if self.horizontal != horizontal or self.direction != direction:
            width, height = (30, STREET_CAR_HEIGHT) if horizontal else (19, 25)
            if not self.emergency_space_clear(nominal_x, nominal_y, width, height):
                return
            self.x, self.y = nominal_x, nominal_y
            self.set_heading(horizontal, direction)
        self.advance(frame_time, ignore_signals=True, destination=destination)
        if (self.x if self.horizontal else self.y) == destination:
            self.waypoint = None

    def restore_patrol_lane(self, frame_time):
        # 추격이 끝나도 화면 가장자리에서 차선을 바꾸는 동작은 마친다.
        if self.horizontal and self.lane in (15, HEIGHT - 15):
            left = next(l for l in AVENUE_LEFTS if l <= self.x <= l + AVENUE_WIDTH)
            target = left + (65 if self.direction > 0 else 25)
            self.advance(frame_time, ignore_signals=True, destination=target)
            if self.x == target:
                self.set_heading(False, 1 if self.lane == 15 else -1)
            return True
        if not self.horizontal and self.lane in (15, WIDTH - 15):
            bottom = next(b for b in self.city.street_bottoms if b <= self.y <= b + STREET_HEIGHT)
            offset = STREET_LANE_OFFSET if self.direction < 0 else STREET_HEIGHT - STREET_LANE_OFFSET
            target = bottom + offset
            self.advance(frame_time, ignore_signals=True, destination=target)
            if self.y == target:
                self.set_heading(True, 1 if self.lane == 15 else -1)
            return True
        return False

    def draw(self):
        super().draw()
        if not self.pursuing:
            return
        x, y = round(self.x), round(self.y) + self.height // 2 + 3
        phase = int(self.flash_time / 0.12) % 2
        red = (255, 72, 77) if phase == 0 else (100, 41, 48)
        blue = (76, 190, 255) if phase == 1 else (40, 70, 123)
        draw_rectangle(x - 7, y - 1, x + 7, y + 5, 22, 26, 32, 255, filled=True)
        draw_rectangle(x - 6, y, x, y + 4, *red, 255, filled=True)
        draw_rectangle(x, y, x + 6, y + 4, *blue, 255, filled=True)
