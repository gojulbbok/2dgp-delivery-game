from pedestrian_art import FRAME_COUNT, TILE_HEIGHT, TILE_WIDTH, make_pedestrian_images


class Pedestrian:
    images = []
    original_clips = (
        ((215, 867, 95, 284), (561, 867, 151, 288), (946, 867, 146, 284)),
        ((195, 480, 127, 290), (573, 479, 138, 291), (950, 478, 145, 292)),
        ((195, 91, 127, 291), (564, 92, 139, 290), (947, 91, 145, 291)),
    )

    extra_side_clips = ((206, 856, 109, 296), (555, 862, 151, 274), (942, 856, 149, 296))

    def __init__(self, city, horizontal, lane, start, end, crossing, model, direction, offset):
        self.city = city
        self.horizontal = horizontal
        self.lane = lane
        self.start = start
        self.end = end
        self.crossing_start, self.crossing_end = crossing
        self.direction = direction
        self.position = start + offset if direction > 0 else end - offset
        self.speed = 38 + model % 3 * 3
        self.crossing = False
        self.wait_time = 0.0
        self.walk_time = 0.0
        if not Pedestrian.images:
            Pedestrian.images = make_pedestrian_images(self.original_clips, self.extra_side_clips)
        self.image = Pedestrian.images[model]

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
        frame = 0
        if self.walk_time > 0:
            duration, count = (0.1, FRAME_COUNT - 1) if self.horizontal else (0.16, 2)
            frame = 1 + int(self.walk_time / duration) % count
        clip = (frame * TILE_WIDTH, (2 - row) * TILE_HEIGHT, TILE_WIDTH, TILE_HEIGHT)
        self.image.clip_composite_draw(*clip, 0, flip, x, y + TILE_HEIGHT / 2,
                                       TILE_WIDTH, TILE_HEIGHT)
