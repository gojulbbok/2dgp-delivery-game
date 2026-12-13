import random
from pico2d import draw_rectangle, load_image
from city import (WIDTH, HEIGHT, ASSETS, STREET_CAR_HEIGHT, STREET_HEIGHT,
                  STREET_LANE_OFFSET, overlaps)


POLICE = 3


class Car:
    images = {}
    pursuing = False
    # 행은 옆면·앞면·뒷면, 열은 택시·승용차·밴이다.
    clips = (
        ((16, 947, 381, 186), (429, 947, 395, 158), (857, 947, 379, 186)),
        ((63, 468, 290, 288), (479, 469, 295, 274), (892, 467, 305, 319)),
        ((76, 62, 265, 276), (486, 62, 282, 258), (906, 61, 277, 308)),
    )

    police_clips = ((34, 155, 866, 375), (1006, 142, 501, 451), (1653, 143, 463, 450))

    def __init__(self, x, direction, y, horizontal=False, model=0, city=None):
        self.x = x
        self.y = y
        self.set_heading(horizontal, direction)
        self.model = model
        self.city = city
        self.speed = random.randint(65, 120)
        filename = 'police_car_v1.png' if model == POLICE else 'city_cars_v1.png'
        if filename not in Car.images:
            Car.images[filename] = load_image(str(ASSETS / filename))
        self.image = Car.images[filename]

    @staticmethod
    def size_for(horizontal):
        return (30, STREET_CAR_HEIGHT) if horizontal else (19, 25)

    def set_heading(self, horizontal, direction):
        self.horizontal = horizontal
        self.direction = direction
        self.lane = self.y if horizontal else self.x
        self.width, self.height = self.size_for(horizontal)

    def bounds(self):
        return (self.x - self.width / 2, self.y - self.height / 2,
                self.x + self.width / 2, self.y + self.height / 2)

    def update(self, frame_time):
        self.advance(frame_time)

    def advance(self, frame_time, turn_line=None, ignore_signals=False, destination=None):
        position = self.x if self.horizontal else self.y
        length = self.width if self.horizontal else self.height
        limit = WIDTH if self.horizontal else HEIGHT
        distance = self.speed * frame_time
        front = position + self.direction * length / 2
        if self.city and not ignore_signals:
            stop_lines = self.city.car_stop_lines(self.horizontal, self.direction)
            if self.city.signal_color(self.horizontal) == 'green':
                stop_lines = [turn_line] if turn_line is not None else ()
            if (self.city.opening_stop_x is not None and self.horizontal and self.direction < 0
                    and self.lane == self.city.street_bottoms[0] + STREET_HEIGHT - STREET_LANE_OFFSET):
                stop_lines = (*stop_lines, self.city.opening_stop_x)
            for stop_line in stop_lines:
                gap = (stop_line - front) * self.direction
                if 0 <= gap < distance:
                    distance = gap
        if self.city:
            # 회전 차량이 합류해도 같은 차선의 앞차를 추월하지 않는다.
            room = float('inf')
            for other in self.city.cars:
                if other is self or other.horizontal != self.horizontal or other.direction != self.direction:
                    continue
                other_position = other.x if self.horizontal else other.y
                gap = (other_position - position) * self.direction
                if other.lane == self.lane and gap > 0:
                    other_length = other.width if self.horizontal else other.height
                    room = min(room, max(0, gap - (length + other_length) / 2 - 4))
            distance = min(distance, room)
            # 인트로는 새 횡단을 막고 교차로 안의 차부터 내보낸다.
            if self.city.opening_rider is None and room < float('inf'):
                # 앞차 뒤에 차 한 대가 들어갈 자리가 없으면 횡단보도 앞에서 기다린다.
                for low, high in self.city.crosswalk_spans[not self.horizontal].values():
                    gap = low - front if self.direction > 0 else front - high
                    if 0 <= gap < distance and room < gap + (high - low) + length:
                        distance = gap
        if destination is not None:
            distance = min(distance, max(0, (destination - position) * self.direction))
        position += self.direction * distance
        if self.direction > 0 and position > limit + length:
            if self.reenter():
                return True
            position = limit + length
        elif self.direction < 0 and position < -length:
            if self.reenter():
                return True
            position = -length
        x, y = (position, self.y) if self.horizontal else (self.x, position)
        if self.city and self.horizontal:
            y = self.city.street_lane_y(x, self.lane, self.direction, length / 2)
        if self.space_clear(x, y, self.horizontal):
            self.x, self.y = x, y
        return False

    def space_clear(self, x, y, horizontal):
        if not self.city:
            return True
        width, height = self.size_for(horizontal)
        candidate = (x - width / 2, y - height / 2, x + width / 2, y + height / 2)
        # 신호를 무시하는 회전 차량과 추격 중인 경찰차도 횡단 중인 사람에게 양보한다.
        for walking_horizontal, area in self.city.active_crossings.values():
            if walking_horizontal != horizontal and overlaps(candidate, area):
                return False
        current = self.bounds()
        if self.city.opening_rider is not None:
            rider_box = self.city.opening_rider.bounds()
            if overlaps(candidate, rider_box) and not overlaps(current, rider_box):
                return False
        # 경찰차가 추격 중이어도 교차 차량과 겹치기 직전에는 양보한다.
        for other in self.city.cars:
            if other is self or not (self.pursuing or other.pursuing):
                continue
            other_box = other.bounds()
            if overlaps(candidate, other_box) and not overlaps(current, other_box):
                return False
        return True

    def reenter(self):
        return self.enter_lane(self.horizontal, self.direction, self.lane)

    def enter_lane(self, horizontal, direction, lane):
        length = 30 if horizontal else 25
        limit = WIDTH if horizontal else HEIGHT
        start = -length if direction > 0 else limit + length
        if self.city:
            for other in self.city.cars:
                if other is self or other.horizontal != horizontal or other.direction != direction:
                    continue
                other_position = other.x if horizontal else other.y
                other_length = other.width if horizontal else other.height
                clearance = (length + other_length) / 2 + 4
                if other.lane == lane and abs(other_position - start) < clearance:
                    return False
        self.x, self.y = (start, lane) if horizontal else (lane, start)
        self.set_heading(horizontal, direction)
        return True

    def draw(self):
        # 화면 위로 달리면 뒷면, 아래로 달리면 앞면을 보여 준다.
        if self.horizontal:
            row = 0
            flip = 'h' if self.direction < 0 else ''
        else:
            row = 2 if self.direction > 0 else 1
            flip = ''
        clip = self.police_clips[row] if self.model == POLICE else self.clips[row][self.model]
        _, _, source_width, source_height = clip
        draw_width, draw_height = self.width, self.height
        if self.horizontal:
            scale = min(self.width / source_width, self.height / source_height)
            draw_width = round(source_width * scale)
            draw_height = round(source_height * scale)
        ground = self.y - draw_height / 2
        half = draw_width / 2
        draw_rectangle(self.x - half + 2, ground - 1, self.x + half + 1, ground + 2,
                       18, 22, 30, 105, filled=True)
        self.image.clip_composite_draw(*clip, 0, flip, self.x, self.y,
                                       draw_width, draw_height)


class TurningCar(Car):
    def __init__(self, x, direction, y, *, horizontal, model, city, turn, junction, exit_lane):
        super().__init__(x, direction, y, horizontal=horizontal, model=model, city=city)
        self.entry_horizontal = horizontal
        self.entry_direction = direction
        self.entry_lane = y if horizontal else x
        self.turn = turn
        self.turn_line = city.car_stop_lines(horizontal, direction)[junction]
        self.exit_lane = exit_lane
        # 좌표계에서 오른쪽과 위쪽이 각각 양수다.
        sign = 1 if turn == 'left' else -1
        self.exit_direction = direction * sign * (1 if horizontal else -1)
        self.crossing = False
        self.turned = False

    def reenter(self):
        if not self.turned:
            return super().reenter()
        if self.enter_lane(self.entry_horizontal, self.entry_direction, self.entry_lane):
            self.turned = False
            return True
        return False

    def update(self, frame_time):
        if self.turned:
            self.advance(frame_time)
            return

        position = self.x if self.horizontal else self.y
        length = self.width if self.horizontal else self.height
        front = position + self.direction * length / 2
        at_line = abs(front - self.turn_line) < 0.001
        if at_line and self.city.turn_allowed(self.horizontal, self.turn):
            self.crossing = True

        if self.crossing:
            self.advance(frame_time, ignore_signals=True, destination=self.exit_lane)
            position = self.x if self.horizontal else self.y
            if position == self.exit_lane and self.space_clear(self.x, self.y, not self.horizontal):
                self.set_heading(not self.horizontal, self.exit_direction)
                self.crossing = False
                self.turned = True
        else:
            self.advance(frame_time, turn_line=self.turn_line)
