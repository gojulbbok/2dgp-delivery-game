from pico2d import draw_rectangle, load_image
from sdl2 import SDL_KEYDOWN, SDL_KEYUP, SDLK_UP, SDLK_DOWN, SDLK_LEFT, SDLK_RIGHT
from city import WIDTH, HEIGHT, ASSETS, overlaps


class Player:
    visual_scale = 1.1

    def __init__(self, obstacles, blocks, cars=None):
        self.x, self.y = 140, 115
        self.size = 20
        self.speed = 200
        self.keys = set()
        self.obstacles = obstacles
        self.blocks = blocks
        self.cars = cars if cars is not None else []
        self.collision_time = 0
        self.image = load_image(str(ASSETS / 'scooter_side.png'))
        self.face_dir = 1

    def bounds(self, x=None, y=None):
        x = self.x if x is None else x
        y = self.y if y is None else y
        half = self.size / 2
        return (x - half, y - half, x + half, y + half)

    def handle_event(self, event):
        if event.key not in (SDLK_UP, SDLK_DOWN, SDLK_LEFT, SDLK_RIGHT):
            return
        if event.type == SDL_KEYDOWN:
            self.keys.add(event.key)
        elif event.type == SDL_KEYUP:
            self.keys.discard(event.key)

    def update(self, frame_time):
        if self.collision_time > 0:
            self.collision_time = max(0, self.collision_time - frame_time)
            return
        dx = int(SDLK_RIGHT in self.keys) - int(SDLK_LEFT in self.keys)
        dy = int(SDLK_UP in self.keys) - int(SDLK_DOWN in self.keys)
        if dx and dy:
            dx *= 0.7071
            dy *= 0.7071
        if dx:
            self.face_dir = 1 if dx > 0 else -1
        half = self.size / 2
        x = max(half, min(WIDTH - half, self.x + dx * self.speed * frame_time))
        y = max(half, min(HEIGHT - half, self.y + dy * self.speed * frame_time))
        hit_obstacle = any(overlaps(self.bounds(x, y), obstacle) for obstacle in self.obstacles)
        hit_car = any(overlaps(self.bounds(x, y), car.bounds()) for car in self.cars)
        if hit_obstacle or hit_car:
            self.collision_time = 0.5
            self.keys.clear()
        else:
            # 블록의 경계에서는 안으로 들어가지 않고 벽을 따라 움직일 수 있다.
            if not any(overlaps(self.bounds(x, self.y), block) for block in self.blocks):
                self.x = x
            if not any(overlaps(self.bounds(self.x, y), block) for block in self.blocks):
                self.y = y

    def draw(self):
        if self.collision_time:
            draw_rectangle(*self.bounds(), 250, 90, 85, 255, filled=True)
        flip = 'h' if self.face_dir < 0 else ''
        width = round(32 * self.visual_scale)
        height = round(24 * self.visual_scale)
        self.image.composite_draw(0, flip, self.x, self.y, width, height)

    def draw_player_marker(self):
        # 2픽셀 단위로 그린 화살표는 건물 위에서도 또렷하게 보인다.
        silhouette = (5, 5, 5, 5, 5, 5, 13, 11, 9, 7, 5, 3, 1)
        scale = self.visual_scale
        marker_height = round(2 * len(silhouette) * scale)
        margin = round((max(silhouette) + 0.5) * scale)
        x = max(margin, min(WIDTH - margin, round(self.x)))
        y = round(self.y)
        above = y + 18 + marker_height <= HEIGHT
        bottom = y + 18 if above else y - 18 - marker_height
        outline = (15, 25, 38, 255)
        for row, half_width in enumerate(silhouette):
            step = len(silhouette) - 1 - row if above else row
            row_bottom = bottom + round(step * 2 * scale)
            row_top = bottom + round((step + 1) * 2 * scale)
            outer = round((half_width + 0.5) * scale)
            draw_rectangle(x - outer, row_bottom, x + outer, row_top, *outline, filled=True)
            if 0 < row < len(silhouette) - 1:
                inner = min(half_width - 1, silhouette[row - 1], silhouette[row + 1])
                color = (162, 245, 249, 255) if row < 5 else (51, 210, 231, 255)
                inner = round((inner + 0.5) * scale)
                draw_rectangle(x - inner, row_bottom, x + inner, row_top, *color, filled=True)
