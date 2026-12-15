from pathlib import Path
from random import Random

import pico2d.pico2d as pico
from pico2d import draw_rectangle, load_image
from sdl2 import (SDL_BLENDMODE_BLEND, SDL_CreateTexture, SDL_GetRenderTarget,
                  SDL_PIXELFORMAT_RGBA8888, SDL_Rect, SDL_RenderSetClipRect,
                  SDL_SetRenderTarget, SDL_SetTextureAlphaMod, SDL_SetTextureBlendMode,
                  SDL_SetTextureColorMod, SDL_TEXTUREACCESS_TARGET)

WIDTH, HEIGHT = 1280, 720
BLOCK_HEIGHT = 92
STREET_HEIGHT = 65
STREET_LANE_OFFSET = 15
STREET_CAR_HEIGHT = 14
AVENUE_WIDTH = 90
AVENUE_LEFTS = (120, 595, 1070)
LONG_BLOCK_SPANS = ((210, 595), (685, 1070))
SIDEWALK_PATH_OFFSET = 26
BUILDING_FRONT_OFFSET = 32
CROSSWALK_OFFSET = 14
WALK_INSET = 8
STOP_GAP = CROSSWALK_OFFSET + 3
# 보행자는 발 좌표에서 위로 24픽셀 그려진다. 내려오는 차는 머리 위에 여백을 둔다.
SOUTHBOUND_GAP = WALK_INSET + 24 + 3
BLOCK_STEP = BLOCK_HEIGHT + STREET_HEIGHT
ASSETS = Path(__file__).resolve().parent / 'assets'


def rectangle(box, color):
    draw_rectangle(*box, *color, filled=True)


def overlaps(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


class City:
    cached_images = {}
    # 직진과 보호 회전 사이에 교차로를 비우는 시간을 둔다.
    signal_phases = (
        ('green', 'red', None, 6.0), ('yellow', 'red', None, 1.0),
        ('red', 'red', None, 2.5), ('red', 'red', (False, 'left'), 3.5),
        ('red', 'red', None, 2.5), ('red', 'red', (False, 'right'), 3.5),
        ('red', 'red', None, 2.5), ('red', 'green', None, 6.0),
        ('red', 'yellow', None, 1.0), ('red', 'red', None, 2.5),
        ('red', 'red', (True, 'left'), 3.5), ('red', 'red', None, 2.5),
        ('red', 'red', (True, 'right'), 3.5), ('red', 'red', None, 2.5),
    )

    def __init__(self):
        # 세로 대로와 가로 스트리트 사이의 블록을 충돌 경계로 사용한다.
        block_rows = range(0, HEIGHT, BLOCK_STEP)
        self.street_bottoms = tuple(y + BLOCK_HEIGHT for y in block_rows
                                    if y + BLOCK_HEIGHT < HEIGHT)
        self.blocks = [(left, y, right, y + BLOCK_HEIGHT)
                       for y in block_rows
                       for left, right in ((0, 120), *LONG_BLOCK_SPANS, (1160, WIDTH))]
        self.cars = []
        # 보행 방향과 횡단보도 중심 좌표로 차량이 비워 둘 구간을 찾는다.
        half = STOP_GAP - WALK_INSET
        self.crosswalk_spans = {
            True: {y: (y - half, y + SOUTHBOUND_GAP - WALK_INSET)
                   for b in self.street_bottoms for y in (b - WALK_INSET, b + STREET_HEIGHT + WALK_INSET)},
            False: {x: (x - half, x + half)
                    for a in AVENUE_LEFTS for x in (a - WALK_INSET, a + AVENUE_WIDTH + WALK_INSET)},
        }
        self.active_crossings = {}
        self.signal_phase = 0
        self.signal_elapsed = 0.0
        self.opening_signal = None
        self.opening_rider = None
        self.opening_stop_x = None
        if 'tree' not in City.cached_images:
            tree = load_image(str(ASSETS / 'street_tree_v1.png'))
            SDL_SetTextureBlendMode(tree.texture, SDL_BLENDMODE_BLEND)
            City.cached_images['tree'] = tree
        self.tree = City.cached_images['tree']
        self.obstacles = []
        self.obstacle_draw_boxes = []
        self.work_zones = []
        self.parked_trucks = []
        curb_overlap = STREET_LANE_OFFSET - STREET_CAR_HEIGHT // 2
        # 아래쪽 차로는 낮은 상가 뒤로 맞추고, 출발 차로의 트럭은 첫 대로 너머에 둔다.
        # 아래에서 위 순서로 (아래 차로 x, 위 차로 x, 아래쪽이 택배차인지).
        parking = (
            ((274, 356, True), (875, 518, False)),
            ((479, 333, False), (810, 970, True)),
            ((491, 292, True), (799, 932, False)),
            ((395, 513, False), (1004, 801, True)),
        )
        for bottom, pairs in zip(self.street_bottoms, parking):
            for lower_x, upper_x, lower_truck in pairs:
                for x, upper, parked in ((lower_x, False, lower_truck),
                                         (upper_x, True, not lower_truck)):
                    width, height = (42, 23) if parked else (40, 18)
                    if upper:
                        zone_bottom = bottom + STREET_HEIGHT - curb_overlap
                    else:
                        zone_bottom = bottom + curb_overlap - height
                    if not parked:
                        zone_bottom += -7 if upper else 7
                    elif not upper:
                        zone_bottom += 6
                    if not upper:
                        zone_bottom += 5
                    box = (x - width // 2, zone_bottom, x + width // 2, zone_bottom + height)
                    self.obstacle_draw_boxes.append(box)
                    # 오토바이는 스프라이트 가장자리를 스쳐도 멈추지 않는다.
                    inset = 0 if upper else 3
                    x1, y1, x2, y2 = box
                    self.obstacles.append((x1 + inset, y1 + inset, x2 - inset, y2 - inset))
                    if parked:
                        self.parked_trucks.append((box, 'h' if upper else ''))
                    else:
                        self.work_zones.append(box)
        self.furniture = {block: self.place_furniture(block) for block in self.blocks}
        if 'parked_truck' not in City.cached_images:
            City.cached_images['parked_truck'] = load_image(str(ASSETS / 'parked_delivery_truck_v1.png'))
        if 'work_zone' not in City.cached_images:
            City.cached_images['work_zone'] = load_image(str(ASSETS / 'road_maintenance_v1.png'))
        self.parked_truck_image = City.cached_images['parked_truck']
        self.parked_truck_clip = (286, 65, 1219, 695)
        self.work_zone_image = City.cached_images['work_zone']
        self.work_zone_clip = (93, 110, 1749, 571)
        if 'ground' not in City.cached_images:
            ground = self.make_ground()
            if ground is not None:
                City.cached_images['ground'] = ground
        self.ground = City.cached_images.get('ground')

    def place_furniture(self, block):
        left, bottom, right, _ = block
        furniture = []
        occupied = self.obstacle_draw_boxes[:]
        # 블록마다 가로 시설의 간격을 달리하고 보행로와 장애물 주변은 비운다.
        rng = Random(bottom * WIDTH + left)
        kinds = ['tree', 'flowers', 'tree', 'bench', 'hydrant', 'bin', 'lamp']
        rng.shuffle(kinds)
        if right - left > 200 and bottom > 0:
            kinds[kinds.index('bin')] = 'sign'
        for i, preferred in enumerate(range(left + 41, right - 24, 48)):
            kind = kinds[i % len(kinds)]
            half = {'tree': 11, 'flowers': 13, 'bench': 12, 'lamp': 6, 'sign': 12}.get(kind, 5)
            preferred += rng.randint(-6, 6)
            for shift in (0, -10, 10, -18, 18):
                x = preferred + shift
                if not left + 22 + half <= x <= right - 22 - half:
                    continue
                margin = (x - half - 3, bottom + 2, x + half + 3, bottom + 24)
                if any(overlaps(margin, box) for box in occupied):
                    continue
                furniture.append((kind, x))
                occupied.append(margin)
                break
        return furniture

    def pedestrian_in_front(self, x, y):
        return any(left <= x <= right and bottom <= y < bottom + BUILDING_FRONT_OFFSET
                   for left, bottom, right, _ in self.blocks)

    def update(self, frame_time):
        if self.opening_signal is not None:
            return
        self.signal_elapsed += frame_time
        while self.signal_elapsed >= self.signal_phases[self.signal_phase][3]:
            self.signal_elapsed -= self.signal_phases[self.signal_phase][3]
            self.signal_phase = (self.signal_phase + 1) % len(self.signal_phases)

    def signal_color(self, horizontal):
        avenue, street, _, _ = self.opening_signal or self.signal_phases[self.signal_phase]
        return street if horizontal else avenue

    def pedestrian_can_enter(self, horizontal, crossing_time):
        remaining = self.signal_phases[self.signal_phase][3] - self.signal_elapsed
        return (self.opening_signal is None and self.signal_color(horizontal) == 'green'
                and remaining >= crossing_time)

    def begin_crossing(self, person, target, crossing_time):
        horizontal = person.horizontal
        if not self.pedestrian_can_enter(horizontal, crossing_time):
            return False

        # 이미 차가 지나가는 중이면 보도에서 기다린다. 진입 후에는 횡단보도 전체를 확보한다.
        x, y = person.node
        low, high = self.crosswalk_spans[horizontal][y if horizontal else x]
        if horizontal:
            left, right = sorted((x, target[0]))
            area = (left + WALK_INSET, low, right - WALK_INSET, high)
        else:
            bottom, top = sorted((y, target[1]))
            area = (low, bottom + WALK_INSET, high, top - WALK_INSET)
        if any(car.horizontal != horizontal and overlaps(car.bounds(), area) for car in self.cars):
            return False
        self.active_crossings[person] = (horizontal, area)
        return True

    def turn_allowed(self, horizontal, turn):
        phase = self.opening_signal or self.signal_phases[self.signal_phase]
        return phase[2] == (horizontal, turn)

    def resume_street_signals(self):
        self.opening_signal = None
        self.opening_rider = None
        self.opening_stop_x = None
        self.signal_phase = next(index for index, phase in enumerate(self.signal_phases)
                                 if phase[1] == 'green')
        self.signal_elapsed = 0.0

    def stop_lines(self, horizontal, direction):
        starts = AVENUE_LEFTS if horizontal else self.street_bottoms
        road_width = AVENUE_WIDTH if horizontal else STREET_HEIGHT
        # 횡단보도 바깥쪽에서 차의 앞부분이 멈춘다.
        offset = -STOP_GAP if direction > 0 else road_width + STOP_GAP
        return [start + offset for start in starts]

    def car_stop_lines(self, horizontal, direction):
        lines = self.stop_lines(horizontal, direction)
        if not horizontal and direction < 0:
            return [line + SOUTHBOUND_GAP - STOP_GAP for line in lines]
        return lines

    def street_lane_y(self, x, lane, direction, half_length):
        # 장애물과 나란해지기 전에 조금씩 중앙선 쪽으로 비킨다.
        clearance = STREET_CAR_HEIGHT / 2 + 1
        shift = 0.0
        for left, bottom, right, top in self.obstacle_draw_boxes:
            if not bottom - clearance < lane < top + clearance:
                continue
            needed = top + clearance - lane if direction > 0 else lane - (bottom - clearance)
            distance = max(left - x, x - right, 0) - half_length
            weight = 1 - min(1.0, max(0.0, distance / 22))
            shift = max(shift, needed * weight)
        return lane + direction * shift

    def refresh_ground(self):
        ground = self.make_ground()
        if ground is not None:
            City.cached_images['ground'] = ground
        else:
            City.cached_images.pop('ground', None)
        self.ground = ground

    def make_ground(self):
        # 도로와 보도는 한 번만 그려 둔다. 렌더 타깃을 지원하지 않으면 직접 그린다.
        texture = SDL_CreateTexture(pico.renderer, SDL_PIXELFORMAT_RGBA8888,
                                    SDL_TEXTUREACCESS_TARGET, WIDTH, HEIGHT)
        if not texture:
            return None
        ground = pico.Image(texture)
        previous = SDL_GetRenderTarget(pico.renderer)
        if SDL_SetRenderTarget(pico.renderer, texture) != 0:
            return None
        try:
            self.draw_ground()
        finally:
            SDL_SetRenderTarget(pico.renderer, previous)
        return ground

    def draw_asphalt(self):
        rng = Random(902)
        # 보수 자국과 철제 맨홀은 차선 표시보다 어둡게 그린다.
        covers = [(left + rng.choice((24, 66)), y + rng.randrange(27, 64))
                  for left in AVENUE_LEFTS for y in range(0, HEIGHT, BLOCK_STEP)
                  if rng.random() < 0.63]
        for bottom in self.street_bottoms:
            for left, right in LONG_BLOCK_SPANS:
                x = rng.randrange(left + 50, right - 50)
                y = bottom + rng.choice((17, 47))
                rectangle((x - 18, y - 6, x + 21, y + 6), (53, 58, 66, 255))
                rectangle((x - 17, y - 5, x + 21, y + 7), (57, 61, 69, 255))
                covers.append((x, y))
        # 캐시를 쓸 수 없는 환경에서는 매 프레임 그릴 노면 무늬 수를 줄인다.
        speckles = 17000 if SDL_GetRenderTarget(pico.renderer) else 600
        for _ in range(speckles):
            x, y = rng.randrange(WIDTH), rng.randrange(HEIGHT)
            shade = rng.choice((-7, -4, 4, 7))
            rectangle((x, y, x + rng.randrange(3), y), (61 + shade, 65 + shade, 73 + shade, 255))
        for x, y in covers:
            for dy, radius in enumerate((3, 5, 6, 6, 6, 5, 3)):
                line = y + dy - 3
                rectangle((x - radius, line, x + radius, line), (37, 41, 49, 255))
                if 0 < dy < 6:
                    rectangle((x - radius + 1, line, x + radius - 1, line), (83, 87, 91, 255))
            for dx in (-3, 0, 3):
                rectangle((x + dx, y - 1, x + dx, y + 1), (44, 48, 56, 255))

    def draw_sidewalk(self, block):
        left, bottom, right, top = block
        rng = Random(left + bottom * WIDTH + 1)
        # 위쪽과 왼쪽에서 오는 빛에 맞춰 연석의 턱과 배수로를 표현한다.
        rectangle((left - 3, bottom - 4, right + 4, top + 2), (30, 33, 41, 105))
        rectangle((left, bottom - 2, right + 1, top), (69, 65, 64, 255))
        rectangle((left, bottom + 1, right, top), (193, 185, 167, 255))
        rectangle((left + 2, bottom + 3, right - 2, top - 2), (131, 128, 121, 255))
        for x in range(left + 3, right - 2, 17):
            edge = min(x + 15, right - 3)
            for y in range(bottom + 4, top - 2, 14):
                if x > left + 15 and x + 15 < right - 15 and y >= bottom + 32:
                    continue
                tone = rng.randint(-6, 6)
                end = min(y + 12, top - 3)
                rectangle((x, y, edge, end), (172 + tone, 166 + tone, 151 + tone, 255))
                rectangle((x, end, edge, end), (191, 184, 167, 255))
            rectangle((x, bottom + 1, x, bottom + 2), (131, 126, 116, 255))
        rectangle((left + 15, bottom + 31, right - 15, top - 2), (121, 119, 111, 255))
        rectangle((left + 17, bottom + 27, right - 11, bottom + 31), (46, 40, 44, 88))
        rectangle((left + 19, bottom + 25, right - 9, bottom + 26), (46, 40, 44, 42))
        if bottom > 0:
            x = left + rng.choice((26, right - left - 39))
            rectangle((x, bottom - 4, x + 12, bottom), (33, 37, 42, 255))
            for dx in range(1, 13, 2):
                rectangle((x + dx, bottom - 3, x + dx, bottom - 1), (100, 99, 93, 255))

    def draw_ground(self):
        rectangle((0, 0, WIDTH, HEIGHT), (61, 65, 73, 255))
        self.draw_asphalt()
        for left in AVENUE_LEFTS:
            self.draw_centerline(left + AVENUE_WIDTH // 2, horizontal=False)
        for bottom in self.street_bottoms:
            self.draw_centerline(bottom + STREET_HEIGHT // 2, horizontal=True)

        # 각 횡단보도를 교차로 입구에 놓아 양끝이 블록 보도에 닿게 한다.
        paint = (227, 224, 209, 255)
        vertical_stripe_count = 8
        vertical_stripe_width = 16
        vertical_stripe_height = 5
        vertical_stripe_step = (STREET_HEIGHT - vertical_stripe_height) / (vertical_stripe_count - 1)
        for left in AVENUE_LEFTS:
            for bottom in self.street_bottoms:
                for dx in range(0, AVENUE_WIDTH, 12):
                    for y in (bottom - CROSSWALK_OFFSET, bottom + STREET_HEIGHT + 2):
                        rectangle((left + dx, y, left + dx + 6, y + 12), paint)
                for index in range(vertical_stripe_count):
                    y = bottom + round(index * vertical_stripe_step)
                    for x in (left - vertical_stripe_width, left + AVENUE_WIDTH):
                        rectangle((x, y, x + vertical_stripe_width, y + vertical_stripe_height), paint)

        # 블록 전체는 통행할 수 없는 영역 그대로 두고 돌 보도로 표현한다.
        for block in self.blocks:
            self.draw_sidewalk(block)
            bottom = block[1]
            for kind, x in self.furniture[block]:
                if kind == 'tree':
                    rectangle((x - 5, bottom + 3, x + 14, bottom + 9), (47, 43, 38, 75))
                    rectangle((x - 9, bottom + 3, x + 9, bottom + 12), (69, 65, 59, 255))
                    rectangle((x - 8, bottom + 4, x + 8, bottom + 11), (201, 190, 169, 255))
                    rectangle((x - 6, bottom + 5, x + 6, bottom + 10), (88, 62, 45, 255))
                    self.tree.clip_draw(249, 269, 699, 787, x, bottom + 13, 21, 22)
                elif kind == 'flowers':
                    self.draw_flowerbed(x, bottom + 10)
                else:
                    self.draw_furniture(kind, x, bottom + 6)

        # 차량이 멈추는 위치를 진행 방향별로 표시한다.
        stop_paint = (183, 181, 171, 255)
        for direction in (1, -1):
            for x in self.stop_lines(True, direction):
                for bottom in self.street_bottoms:
                    middle = bottom + STREET_HEIGHT // 2
                    low, high = (bottom, middle) if direction > 0 else (middle, bottom + STREET_HEIGHT)
                    rectangle((x - 1, low + 2, x + 1, high - 2), stop_paint)
            for y in self.stop_lines(False, direction):
                for left in AVENUE_LEFTS:
                    middle = left + AVENUE_WIDTH // 2
                    low, high = (left, middle) if direction > 0 else (middle, left + AVENUE_WIDTH)
                    rectangle((low + 2, y - 1, high - 2, y + 1), stop_paint)

    def draw(self):
        if self.ground:
            self.ground.draw(WIDTH // 2, HEIGHT // 2)
        else:
            self.draw_ground()

        for left in AVENUE_LEFTS:
            for bottom in self.street_bottoms:
                right = left + AVENUE_WIDTH
                top = bottom + STREET_HEIGHT
                self.draw_signal(left - 6, bottom - 8, 1, horizontal=False)
                self.draw_signal(right + 6, top + 8, -1, horizontal=False)
                self.draw_signal(left - 6, top + 8, -1, horizontal=True)
                self.draw_signal(right + 6, bottom - 8, 1, horizontal=True)

        for left, bottom, right, _ in self.obstacle_draw_boxes:
            rectangle((left + 2, bottom - 1, right, bottom + 2), (18, 22, 30, 100))
        for box in self.work_zones:
            self.draw_work_zone(box)
        for (left, bottom, right, top), flip in self.parked_trucks:
            # 옆모습으로 그려 가로 도로와 같은 방향으로 주차한다.
            self.parked_truck_image.clip_composite_draw(*self.parked_truck_clip, 0, flip,
                                            (left + right) / 2, (bottom + top) / 2,
                                            right - left, top - bottom)

    def draw_centerline(self, center, horizontal):
        # 각 도로 구간에 차선을 새로 맞춰 정지선 너머로 삐져나오지 않게 한다.
        starts = [0] + self.stop_lines(horizontal, -1)
        ends = self.stop_lines(horizontal, 1) + [WIDTH if horizontal else HEIGHT]
        paint = (221, 178, 75, 255)
        for start, end in zip(starts, ends):
            count = (end - start - 4) // 24
            if count < 1:
                continue
            first = start + (end - start - (12 + 24 * (count - 1))) // 2
            for index in range(count):
                low = first + index * 24
                high = low + 12
                for stripe in (center - 2, center + 1):
                    box = ((low, stripe, high, stripe + 1) if horizontal
                           else (stripe, low, stripe + 1, high))
                    if not any(overlaps(box, obstacle) for obstacle in self.obstacle_draw_boxes):
                        rectangle(box, paint)

    def draw_work_zone(self, box):
        left, bottom, right, top = box
        self.work_zone_image.clip_draw(*self.work_zone_clip,
                                       (left + right) / 2, (bottom + top) / 2,
                                       right - left, top - bottom)

    def draw_furniture(self, kind, x, y):
        iron = (36, 47, 51, 255)
        highlight = (132, 149, 142, 255)

        def paint(left, bottom, right, top, color):
            rectangle((x + left, y + bottom, x + right, y + top), color)

        paint(-3, -1, 7, 1, (51, 45, 43, 90))
        if kind == 'bench':
            for dx in (-8, 7):
                paint(dx, 0, dx + 1, 9, iron)
            for dy in (3, 6, 9):
                paint(-10, dy - 1, 10, dy + 1, (83, 52, 41, 255))
                paint(-9, dy, 9, dy, (184, 101, 53, 255))
                paint(-9, dy + 1, 9, dy + 1, (229, 162, 89, 255))
            for dx in (-10, 9):
                paint(dx, 2, dx + 1, 6, iron)
        elif kind == 'hydrant':
            paint(-3, 0, 3, 1, iron)
            paint(-2, 2, 2, 10, (109, 44, 34, 255))
            paint(-4, 5, 4, 7, (142, 47, 32, 255))
            paint(-2, 2, 0, 10, (218, 64, 36, 255))
            paint(-3, 8, 3, 9, (246, 102, 51, 255))
            paint(-1, 5, 0, 6, (255, 188, 109, 255))
            paint(-1, 11, 1, 11, iron)
        elif kind == 'bin':
            paint(-4, 0, 4, 11, iron)
            paint(-3, 1, 3, 8, (52, 94, 84, 255))
            for dx in (-3, -1, 1):
                paint(dx, 2, dx, 8, (83, 126, 104, 255))
            paint(-5, 10, 5, 11, (46, 62, 61, 255))
            paint(-4, 11, 3, 11, highlight)
        elif kind == 'sign':
            from hud import GLYPHS

            paint(-1, 0, 0, 15, iron)
            paint(0, 2, 0, 14, highlight)
            paint(-11, 12, 11, 21, iron)
            paint(-10, 13, 10, 20, (26, 101, 77, 255))
            paint(-10, 20, 10, 20, (88, 165, 125, 255))
            name = f'{40 + y // BLOCK_STEP} ST'
            for index, char in enumerate(name):
                for row, bits in enumerate(GLYPHS[char]):
                    for col in range(3):
                        if bits & (4 >> col):
                            dx = index * 4 + col - 9
                            paint(dx, 18 - row, dx, 18 - row, (235, 240, 210, 255))
        elif kind == 'lamp':
            paint(-2, 0, 2, 2, iron)
            paint(-1, 3, 1, 18, iron)
            paint(-1, 4, -1, 16, highlight)
            paint(-3, 17, 3, 22, iron)
            paint(-2, 18, 2, 21, (241, 186, 94, 255))
            paint(-1, 19, 1, 21, (255, 245, 197, 255))
            paint(-4, 22, 4, 22, iron)
            paint(-2, 23, 2, 23, iron)
            paint(0, 24, 0, 24, iron)

    def draw_flowerbed(self, x, y):
        rectangle((x - 13, y - 6, x + 13, y + 5), (55, 44, 40, 255))
        rectangle((x - 12, y - 4, x + 12, y), (147, 89, 63, 255))
        rectangle((x - 12, y, x + 12, y + 3), (194, 131, 90, 255))
        rectangle((x - 10, y + 2, x + 10, y + 6), (55, 84, 47, 255))
        for dx, dy, color in ((-7, 6, (234, 145, 143, 255)),
                              (-2, 8, (249, 208, 115, 255)),
                              (4, 6, (234, 145, 143, 255)),
                              (8, 8, (249, 208, 115, 255))):
            rectangle((x + dx - 2, y + dy - 2, x + dx + 3, y + dy + 1),
                      (92, 125, 58, 255))
            rectangle((x + dx, y + dy, x + dx + 2, y + dy + 2), color)
            rectangle((x + dx, y + dy + 1, x + dx + 1, y + dy + 2),
                      (255, 231, 190, 255))

    def draw_signal(self, x, y, toward_road, horizontal):
        dark = (34, 37, 38, 255)
        rectangle((x - 3, y, x + 4, y + 3), dark)
        rectangle((x - 1, y + 2, x + 2, y + 37), (73, 79, 78, 255))
        rectangle((x, y + 4, x + 1, y + 37), (140, 146, 137, 255))

        signal = self.signal_color(horizontal)
        for offset, walk_horizontal in ((-5, True), (5, False)):
            head = x + offset
            rectangle((head - 4, y + 12, head + 5, y + 24), dark)
            marker = (139, 156, 157, 255)
            if walk_horizontal:
                rectangle((head - 2, y + 13, head + 3, y + 14), marker)
            else:
                rectangle((head, y + 13, head + 1, y + 16), marker)
            if self.pedestrian_can_enter(walk_horizontal, 0):
                white = (246, 241, 218, 255)
                for dx, dy in ((0, 21), (0, 19), (0, 18), (-1, 18),
                               (1, 19), (-1, 17), (-2, 16), (1, 16)):
                    rectangle((head + dx, y + dy, head + dx + 1, y + dy + 1), white)
            else:
                red = (239, 97, 75, 255)
                rectangle((head - 1, y + 17, head + 2, y + 20), red)
                rectangle((head, y + 20, head + 2, y + 22), red)

        # 차도 쪽으로 뻗은 팔에 차량용 3색 신호를 단다.
        head_x = x + toward_road * 11
        rectangle((min(x, head_x), y + 35, max(x, head_x) + 1, y + 38),
                  (102, 110, 106, 255))
        rectangle((head_x - 4, y + 22, head_x + 5, y + 39), dark)
        rectangle((head_x - 3, y + 23, head_x + 4, y + 38), (158, 113, 47, 255))
        for light, dy, lit, dim in (
                ('red', 34, (255, 83, 66, 255), (99, 50, 42, 255)),
                ('yellow', 29, (255, 210, 73, 255), (114, 86, 39, 255)),
                ('green', 24, (89, 241, 126, 255), (43, 91, 61, 255))):
            rectangle((head_x - 3, y + dy + 3, head_x + 4, y + dy + 4), dark)
            color = lit if signal == light else dim
            rectangle((head_x - 2, y + dy, head_x + 3, y + dy + 3), color)

        # 원형 직진 신호 위에 좌·우회전 화살표를 나란히 표시한다.
        rectangle((head_x - 10, y + 39, head_x + 10, y + 47), dark)
        for turn, dx, sign in (('left', -5, -1), ('right', 5, 1)):
            color = (89, 241, 126, 255) if self.turn_allowed(horizontal, turn) else (64, 92, 71, 255)
            center = head_x + dx
            tip = center + sign * 3
            rectangle((center - 3, y + 42, center + 4, y + 44), color)
            for step in (1, 2):
                px = tip - sign * step
                rectangle((px, y + 42 - step, px + 1, y + 44 + step), color)



class Building:
    images = {}
    # 이미지의 투명 여백을 제외한 영역 (왼쪽, 아래, 너비, 높이)
    sprites = {
        'brick': ('building_brick_v1.png', (304, 136, 582, 1073)),
        'apartment': ('building_apartment_v1.png', (215, 104, 745, 1124)),
        'store': ('building_store_v1.png', (210, 166, 778, 994)),
        'cafe': ('building_cafe_v1.png', (262, 81, 669, 1186)),
        'tall_brick': ('building_tall_brick_v1.png', (182, 56, 705, 1383)),
        'green_store': ('building_green_store_v1.png', (201, 98, 799, 1116)),
        'brownstone': ('building_brownstone_v1.png', (275, 48, 635, 1215)),
        'diner': ('building_diner_v1.png', (93, 226, 1215, 643)),
        'warehouse': ('building_warehouse_v1.png', (243, 82, 707, 1117)),
    }

    def __init__(self, box, player, block_area, kind):
        self.box = box
        self.player = player
        self.block_area = block_area
        self.kind = kind
        # 주차 차량을 위해 낮춘 지붕은 비워 둔다.
        self.water_tower = kind == 'green_store' and box[3] - box[1] >= 65
        filename, self.clip = Building.sprites[kind]
        if kind not in Building.images:
            image = load_image(str(ASSETS / filename))
            SDL_SetTextureBlendMode(image.texture, SDL_BLENDMODE_BLEND)
            SDL_SetTextureColorMod(image.texture, 235, 237, 240)
            Building.images[kind] = image
        self.image = Building.images[kind]

    def update(self, frame_time):
        pass

    def draw_water_tower(self, x, y, alpha):
        # 목재 물탱크와 철제 받침을 옥상의 왼쪽에 얹는다.
        def paint(left, bottom, right, top, color):
            rectangle((x + left, y + bottom, x + right, y + top), (*color, alpha))

        steel = (41, 43, 50)
        for dx in (-5, 4):
            paint(dx, 0, dx + 1, 5, steel)
        paint(-7, 5, 7, 17, steel)
        paint(-6, 6, 5, 16, (145, 82, 50))
        paint(-5, 6, -3, 16, (193, 128, 70))
        paint(3, 6, 5, 16, (98, 59, 47))
        for band in (7, 11, 15):
            paint(-6, band, 6, band, (66, 57, 53))
            paint(-5, band, -2, band, (125, 114, 96))
        for row, half in enumerate((8, 6, 4, 2, 0)):
            paint(-half, 17 + row, half, 17 + row, steel)
            if row < 4:
                paint(-half + 1, 17 + row, 0, 17 + row, (99, 111, 119))

    def draw(self):
        x1, y1, x2, y2 = self.box
        # 오토바이가 지붕에 접근하면 미리 비춰서 인접한 건물 사이에서도 시야를 유지한다.
        alpha = 255
        if self.player.visible:
            dx = max(x1 - self.player.x, self.player.x - x2, 0)
            roof = y2 + 16 if self.water_tower else y2
            dy = max(self.player.y - roof, y1 - self.player.y, 0)
            distance = max((dx - 19) / 53, (dy - 15) / 30)
            if distance < 1:
                t = max(0, distance)
                alpha = round(55 + 200 * t * t * (3 - 2 * t))
        if self.water_tower:
            self.draw_water_tower(x1 + 17, y2 - 5, max(0, (alpha - 55) * 255 // 200))
        if alpha == 255:
            self.draw_sprite(255)
            return

        # 도로 경계 아래 16픽셀에서만 투명도를 점차 복구해 가게 입구는 선명하게 둔다.
        curb = y1 + BLOCK_HEIGHT - BUILDING_FRONT_OFFSET
        try:
            self.draw_band(curb, y2, alpha)
            for offset in range(0, 16, 4):
                opacity = alpha + (255 - alpha) * (offset + 2) // 16
                self.draw_band(curb - offset - 4, curb - offset, opacity)
            self.draw_band(y1, curb - 16, 255)
        finally:
            SDL_RenderSetClipRect(pico.renderer, None)

    def draw_band(self, bottom, top, alpha):
        if top > bottom:
            clip = SDL_Rect(0, HEIGHT - top, WIDTH, top - bottom)
            SDL_RenderSetClipRect(pico.renderer, clip)
            self.draw_sprite(alpha)

    def draw_sprite(self, alpha):
        x1, y1, x2, y2 = self.box
        SDL_SetTextureAlphaMod(self.image.texture, alpha)
        self.image.clip_draw(*self.clip, (x1 + x2) / 2, (y1 + y2) / 2,
                             x2 - x1, y2 - y1)
