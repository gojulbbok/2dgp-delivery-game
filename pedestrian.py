from pico2d import load_image
from city import ASSETS


class Pedestrian:
    images = {}
    models = (
        ('pedestrian_orange_v1.png', (
            ((215, 867, 95, 284), (561, 867, 151, 288), (946, 867, 146, 284)),
            ((195, 480, 127, 290), (573, 479, 138, 291), (950, 478, 145, 292)),
            ((195, 91, 127, 291), (564, 92, 139, 290), (947, 91, 145, 291)),
        )),
        ('pedestrian_mint_v1.png', (
            ((184, 860, 125, 300), (560, 860, 150, 300), (953, 860, 146, 300)),
            ((178, 479, 127, 299), (567, 479, 138, 299), (968, 479, 135, 299)),
            ((178, 87, 127, 303), (565, 87, 136, 303), (968, 87, 132, 303)),
        )),
    )

    def __init__(self, city, horizontal, lane, start, end, crossing, model, direction, offset):
        self.city = city
        self.horizontal = horizontal
        self.lane = lane
        self.start = start
        self.end = end
        self.crossing_start, self.crossing_end = crossing
        self.direction = direction
        self.position = start + offset if direction > 0 else end - offset
        self.speed = 38 + model * 4
        self.crossing = False
        self.wait_time = 0.0
        self.walk_time = 0.0
        filename, self.clips = self.models[model]
        if filename not in Pedestrian.images:
            Pedestrian.images[filename] = load_image(str(ASSETS / filename))
        self.image = Pedestrian.images[filename]

    def update(self, frame_time):
        if self.wait_time > 0:
            self.wait_time = max(0.0, self.wait_time - frame_time)
            return

        direction = self.direction
        entry, exit = self.crossing_start, self.crossing_end
        if direction < 0:
            entry, exit = exit, entry
        destination = self.end if direction > 0 else self.start
        distance = min(self.speed * frame_time, abs(destination - self.position))
        candidate = self.position + direction * distance

        # 신호가 꺼지기 전에 건널 시간이 있을 때만 보도에서 출발한다.
        approaching = not self.crossing and (entry - self.position) * direction >= 0
        if approaching and (candidate - entry) * direction >= 0:
            crossing_time = abs(exit - entry) / self.speed
            if self.city.pedestrian_can_enter(self.horizontal, crossing_time):
                self.crossing = True
            else:
                candidate = entry

        if self.crossing and (candidate - exit) * direction >= 0:
            self.crossing = False

        self.walk_time = self.walk_time + frame_time if candidate != self.position else 0.0
        self.position = candidate
        if self.position == destination:
            self.direction = -direction
            self.wait_time = 0.45
            self.walk_time = 0.0

    def draw(self):
        if self.horizontal:
            x, y = self.position, self.lane
            row = 0
            flip = 'h' if self.direction < 0 else ''
        else:
            x, y = self.lane, self.position
            row = 2 if self.direction > 0 else 1
            flip = ''
        frame = 0 if self.walk_time == 0 else 1 + int(self.walk_time / 0.16) % 2
        clip = self.clips[row][frame]
        height = 21
        width = round(height * clip[2] / clip[3])
        self.image.clip_composite_draw(*clip, 0, flip, x, y + height / 2, width, height)
