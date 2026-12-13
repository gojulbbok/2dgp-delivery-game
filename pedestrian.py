from collections import deque
from random import choice

from city import AVENUE_LEFTS, AVENUE_WIDTH, STREET_HEIGHT, SIDEWALK_PATH_OFFSET, WALK_INSET
from pedestrian_art import FRAME_COUNT, TILE_HEIGHT, TILE_WIDTH, make_pedestrian_images


def build_sidewalks(city):
    paths = {}

    def connect(*points, crosswalk=False):
        for a, b in zip(points, points[1:]):
            paths.setdefault(a, {})[b] = crosswalk
            paths.setdefault(b, {})[a] = crosswalk

    for left, bottom, right, top in city.blocks:
        x1, x2 = left + WALK_INSET, right - WALK_INSET
        y1, y2 = bottom + WALK_INSET, top - WALK_INSET
        walkway = bottom + SIDEWALK_PATH_OFFSET
        # 건물 앞에서는 가로수와 화단 안쪽 통로를 따라 걷는다.
        connect((x1, y1), (x1, walkway), (x2, walkway), (x2, y1))
        connect((x1, walkway), (x1, y2), (x2, y2), (x2, walkway))

    for left in AVENUE_LEFTS:
        right = left + AVENUE_WIDTH
        for bottom in city.street_bottoms:
            top = bottom + STREET_HEIGHT
            for y in (bottom - WALK_INSET, top + WALK_INSET):
                connect((left - WALK_INSET, y), (right + WALK_INSET, y), crosswalk=True)
            for x in (left - WALK_INSET, right + WALK_INSET):
                connect((x, bottom - WALK_INSET), (x, top + WALK_INSET), crosswalk=True)
    return paths


def find_route(paths, start, destination):
    # 폭 우선 탐색으로 목적지까지 갈 수 있는 보도와 횡단보도를 찾는다.
    parents = {start: None}
    pending = deque([start])
    while pending:
        node = pending.popleft()
        if node == destination:
            route = deque()
            while node != start:
                route.appendleft(node)
                node = parents[node]
            return route
        for next_node in paths[node]:
            if next_node not in parents:
                parents[next_node] = node
                pending.append(next_node)
    raise ValueError('Pedestrian destination is not connected')


class Pedestrian:
    images = []
    original_clips = (
        ((215, 867, 95, 284), (561, 867, 151, 288), (946, 867, 146, 284)),
        ((195, 480, 127, 290), (573, 479, 138, 291), (950, 478, 145, 292)),
        ((195, 91, 127, 291), (564, 92, 139, 290), (947, 91, 145, 291)),
    )

    extra_side_clips = ((206, 856, 109, 296), (555, 862, 151, 274), (942, 856, 149, 296))

    def __init__(self, city, paths, start, model):
        self.city = city
        self.paths = paths
        self.node = start
        self.x, self.y = start
        self.horizontal = True
        self.direction = 1
        self.speed = 38 + model % 3 * 3
        self.crossing = False
        self.walk_time = 0.0
        self.route = deque()
        self.choose_route()
        if not Pedestrian.images:
            Pedestrian.images = make_pedestrian_images(self.original_clips, self.extra_side_clips)
        self.image = Pedestrian.images[model]

    def choose_route(self):
        # 목적지는 적어도 한 블록 이상 떨어진 보도에서 고른다.
        x, y = self.node
        destinations = [point for point in self.paths
                        if abs(point[0] - x) + abs(point[1] - y) >= 220]
        self.route = find_route(self.paths, self.node, choice(destinations))

    def update(self, frame_time):
        remaining = self.speed * frame_time
        moved = False
        while remaining > 0:
            if not self.route:
                self.choose_route()

            target = self.route[0]
            horizontal = target[1] == self.node[1]
            start = self.node[0] if horizontal else self.node[1]
            end = target[0] if horizontal else target[1]
            position = self.x if horizontal else self.y
            self.horizontal = horizontal
            self.direction = 1 if end > start else -1

            if self.paths[self.node][target] and not self.crossing:
                crossing_time = abs(end - start) / self.speed
                if not self.city.begin_crossing(self, target, crossing_time):
                    break
                self.crossing = True

            distance = abs(end - position)
            travel = min(remaining, distance)
            position = end if travel == distance else position + self.direction * travel
            if horizontal:
                self.x = position
            else:
                self.y = position
            moved = moved or travel > 0
            remaining -= travel

            if position == end:
                self.node = self.route.popleft()
                if self.crossing:
                    del self.city.active_crossings[self]
                    self.crossing = False
        self.walk_time = self.walk_time + frame_time if moved else 0.0

    def bounds(self):
        return self.x - 5, self.y - 4, self.x + 5, self.y + 5

    def draw(self, in_front=False):
        if self.city.pedestrian_in_front(self.x, self.y) != in_front:
            return
        if self.horizontal:
            row = 0
            flip = 'h' if self.direction < 0 else ''
        else:
            row = 2 if self.direction > 0 else 1
            flip = ''
        frame = 0
        if self.walk_time > 0:
            duration, count = (0.1, FRAME_COUNT - 1) if self.horizontal else (0.16, 2)
            frame = 1 + int(self.walk_time / duration) % count
        clip = (frame * TILE_WIDTH, (2 - row) * TILE_HEIGHT, TILE_WIDTH, TILE_HEIGHT)
        self.image.clip_composite_draw(*clip, 0, flip, self.x, self.y + TILE_HEIGHT / 2,
                                       TILE_WIDTH, TILE_HEIGHT)
