from pathlib import Path
from pico2d import draw_rectangle, load_image
from sdl2 import SDL_SetTextureAlphaMod, SDL_SetTextureBlendMode, SDL_BLENDMODE_BLEND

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
BLOCK_STEP = BLOCK_HEIGHT + STREET_HEIGHT
ASSETS = Path(__file__).resolve().parent / 'assets'


def rectangle(box, color):
    draw_rectangle(*box, *color, filled=True)


def overlaps(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


class City:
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
        self.signal_phase = 0
        self.signal_elapsed = 0.0
        self.opening_signal = None
        self.opening_rider = None
        self.opening_stop_x = None
        self.tree = load_image(str(ASSETS / 'street_tree_v1.png'))
        SDL_SetTextureBlendMode(self.tree.texture, SDL_BLENDMODE_BLEND)
        self.obstacles = []
        self.obstacle_draw_boxes = []
        self.work_zones = []
        self.parked_trucks = []
        curb_overlap = STREET_LANE_OFFSET - STREET_CAR_HEIGHT // 2
        for row, bottom in enumerate(self.street_bottoms):
            for index, (left, right) in enumerate(LONG_BLOCK_SPANS):
                lower_truck = (row + index) % 2 == 0
                lower_x = (left + right) // 2
                # 위쪽은 화단과 다음 가로수 사이의 빈 보도를 이용한다.
                upper_x = left + (112 if (row + index) % 2 == 0 else 217)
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
        self.plants = {}
        for block in self.blocks:
            self.plants[block] = self.place_plants(block)
        self.parked_truck_image = load_image(str(ASSETS / 'parked_delivery_truck_v1.png'))
        self.parked_truck_clip = (286, 65, 1219, 695)
        self.work_zone_image = load_image(str(ASSETS / 'road_maintenance_v1.png'))
        self.work_zone_clip = (93, 110, 1749, 571)


    def place_plants(self, block):
        left, bottom, right, _ = block
        plants = []
        occupied = self.obstacle_draw_boxes[:]
        # 가로수·화단을 도로 쪽에 모으고, 가게 앞 보행 통로와 모서리는 비워 둔다.
        for kind, start, half in (('tree', 38, 11), ('flowers', 76, 13)):
            for preferred in range(left + start, right - 25, 105):
                for shift in (0, -15, 15, -28, 28):
                    x = preferred + shift
                    if not left + 22 + half <= x <= right - 22 - half:
                        continue
                    margin = (x - half - 3, bottom + 2, x + half + 3, bottom + 24)
                    if any(overlaps(margin, box) for box in occupied):
                        continue
                    plants.append((kind, x))
                    occupied.append(margin)
                    break
        return plants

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
        offset = -CROSSWALK_OFFSET - 3 if direction > 0 else road_width + CROSSWALK_OFFSET + 3
        return [start + offset for start in starts]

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

    def draw(self):
        # 애비뉴와 스트리트가 교차하는 짙은 아스팔트 바탕.
        rectangle((0, 0, WIDTH, HEIGHT), (59, 62, 63, 255))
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
            left, bottom, right, top = block
            rectangle((left, bottom, right, top), (93, 91, 86, 255))
            rectangle((left + 3, bottom + 3, right - 3, top - 3), (166, 158, 141, 255))
            for x in range(left + 24, right - 3, 24):
                rectangle((x, bottom + 4, x + 1, top - 4), (146, 139, 126, 255))
            for y in range(bottom + 24, top - 3, 24):
                rectangle((left + 4, y, right - 4, y + 1), (146, 139, 126, 255))
            # 건물 앞 보도와 뒤쪽 건물 부지를 색으로 구분한다.
            rectangle((left + 15, bottom + 29, right - 15, top - 15), (133, 126, 114, 255))
            rectangle((left + 15, bottom + 27, right - 15, bottom + 29), (112, 106, 96, 255))
            # 보도를 가로질러 이어지는 보행 공간과 도로 쪽 식재 구역.
            rectangle((left + 6, bottom + 23, right - 6, bottom + 28), (181, 173, 156, 255))
            for kind, x in self.plants[block]:
                if kind == 'tree':
                    rectangle((x - 9, bottom + 3, x + 9, bottom + 12), (69, 65, 59, 255))
                    rectangle((x - 8, bottom + 4, x + 8, bottom + 11), (201, 190, 169, 255))
                    rectangle((x - 6, bottom + 5, x + 6, bottom + 10), (88, 62, 45, 255))
                    self.tree.clip_draw(249, 269, 699, 787, x, bottom + 13, 21, 22)
                else:
                    self.draw_flowerbed(x, bottom + 10)

            # 도로와 만나는 보도 가장자리.
            rectangle((left, bottom, right, bottom + 3), (202, 194, 177, 255))
            rectangle((left, top - 3, right, top), (113, 109, 100, 255))

        # 교차로의 네 모서리에서 가로·세로 보행 신호를 함께 표시한다.
        for left in AVENUE_LEFTS:
            for bottom in self.street_bottoms:
                right = left + AVENUE_WIDTH
                top = bottom + STREET_HEIGHT
                self.draw_signal(left - 6, bottom - 8, 1, horizontal=False)
                self.draw_signal(right + 6, top + 8, -1, horizontal=False)
                self.draw_signal(left - 6, top + 8, -1, horizontal=True)
                self.draw_signal(right + 6, bottom - 8, 1, horizontal=True)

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
        filename, self.clip = Building.sprites[kind]
        if kind not in Building.images:
            image = load_image(str(ASSETS / filename))
            SDL_SetTextureBlendMode(image.texture, SDL_BLENDMODE_BLEND)
            Building.images[kind] = image
        self.image = Building.images[kind]

    def update(self, frame_time):
        pass

    def draw(self):
        # 진입 전에는 모든 건물을 살짝 투명하게 그린다.
        # 같은 블록의 건물은 하나의 영역을 기준으로 함께 가린다.
        behind = overlaps(self.player.bounds(), self.block_area)
        # 가려진 상태에서 충돌하면 멈춰 있는 동안 뒤편 상황을 보여준다.
        if behind and self.player.collision_time > 0:
            alpha = 85
        else:
            alpha = 255 if behind else 135
        x1, y1, x2, y2 = self.box
        SDL_SetTextureAlphaMod(self.image.texture, alpha)
        self.image.clip_draw(*self.clip, (x1 + x2) / 2, (y1 + y2) / 2,
                             x2 - x1, y2 - y1)
