from math import cos, tau

import pico2d.pico2d as pico
from pico2d import Image, draw_line, draw_rectangle
from sdl2 import (SDL_KEYDOWN, SDL_KEYUP, SDLK_UP, SDLK_DOWN, SDLK_LEFT, SDLK_RIGHT,
                  SDL_BLENDMODE_BLEND, SDL_CreateTexture, SDL_DestroyTexture,
                  SDL_GetKeyboardState, SDL_PIXELFORMAT_RGBA32,
                  SDL_SCANCODE_DOWN, SDL_SCANCODE_LEFT, SDL_SCANCODE_RIGHT,
                  SDL_SCANCODE_UP, SDL_SetTextureBlendMode,
                  SDL_TEXTUREACCESS_STATIC, SDL_UpdateTexture)
from city import ASSETS, WIDTH, HEIGHT, overlaps
from markers import BLUE_ARROW, arrow_height, draw_arrow
from pedestrian_art import read_sprite_pixels


IMPACT_FLASH = (
    '......r..........',
    '......ro.........',
    '......ro.....rr..',
    '.rr...ryo..roy...',
    '..ror.ryyroyy....',
    '...royywwyyo.....',
    '....oywwwyyorr...',
    '..roywwwwwwyyyoor',
    'rooyywwwwwyor....',
    '....rywwwyyo.....',
    '....oyywyroyr....',
    '...ryorry..ror...',
    '..ro...ro....rr..',
    '.r.....r.........',
    '.......r.........',
)
FLASH_COLORS = {'r': (198, 54, 28), 'o': (255, 124, 24),
                'y': (255, 209, 48), 'w': (255, 252, 211)}


def tint_gear(pixels, pitch, left, top, region):
    x1, y1, x2, y2 = region
    for y in range(top + y1, top + y2):
        start = y * pitch + (left + x1) * 4
        for i in range(start, start + (x2 - x1) * 4, 4):
            r, g, b, a = pixels[i:i + 4]
            if a and r > 120 and g > 70 and b < g * 0.8 and r > g:
                # 원래 명암을 살려 노란 부분만 하늘색으로 바꾼다.
                pixels[i] = min(220, 15 + b)
                pixels[i + 1] = min(255, g + 18)
                pixels[i + 2] = r


def load_rider_image(filename, clips, gear_regions):
    # 원본 시트는 유지하고 로딩할 때 한 번만 색상을 바꾼다.
    raw, pitch, height = read_sprite_pixels(filename)
    pixels = bytearray(raw)
    for frames in clips.values():
        for left, bottom, _, h in frames:
            top = height - bottom - h
            for region in gear_regions:
                tint_gear(pixels, pitch, left, top, region)

    texture = SDL_CreateTexture(pico.renderer, SDL_PIXELFORMAT_RGBA32,
                                SDL_TEXTUREACCESS_STATIC, pitch // 4, height)
    if not texture:
        raise RuntimeError(f'Could not create texture for {filename}')
    if (SDL_UpdateTexture(texture, None, bytes(pixels), pitch) != 0 or
            SDL_SetTextureBlendMode(texture, SDL_BLENDMODE_BLEND) != 0):
        SDL_DestroyTexture(texture)
        raise RuntimeError(f'Could not load texture for {filename}')
    return Image(texture)


class Player:
    cached_images = {}
    visual_scale = 0.99
    max_durability = 5
    collision_duration = 0.5
    invulnerability_duration = 1.5
    frame_duration = {'idle': 0.24, 'drive': 0.09, 'impact': collision_duration / 3}

    animation_clips = {
        'idle': ((105, 728, 305, 265), (617, 728, 305, 258), (1129, 728, 305, 263)),
        'drive': ((105, 389, 305, 266), (617, 389, 305, 266), (1129, 389, 305, 266)),
        'impact': ((98, 35, 314, 270), (614, 36, 310, 267), (1129, 37, 305, 269)),
    }

    vertical_clips = {
        'front': {
            'idle': ((202, 713, 172, 283), (683, 717, 170, 283), (1163, 713, 172, 276)),
            'drive': ((202, 366, 172, 284), (683, 378, 170, 280), (1163, 366, 171, 280)),
            'impact': ((202, 28, 172, 278), (683, 37, 170, 284), (1163, 28, 172, 275)),
        },
        'rear': {
            'idle': ((184, 722, 146, 260), (696, 732, 144, 260), (1208, 718, 146, 261)),
            'drive': ((184, 384, 146, 261), (695, 380, 147, 258), (1208, 388, 145, 261)),
            'impact': ((184, 45, 146, 260), (695, 33, 147, 257), (1208, 45, 146, 263)),
        },
    }

    def __init__(self, obstacles, blocks, cars=None, audio=None):
        self.x, self.y = 140, 115
        self.size = 20
        self.speed = 200
        self.visible = True
        self.keys = set()
        self.obstacles = obstacles
        self.blocks = blocks
        self.cars = cars if cars is not None else []
        self.audio = audio
        self.durability = self.max_durability
        self.collision_time = 0
        self.invulnerability_time = 0.0
        self.impact_point = (0, 0)
        self.crash_sound = None
        if self.audio is None and pico.audio_on:
            try:
                self.crash_sound = pico.load_wav(str(ASSETS / 'rider_crash.wav'))
                self.crash_sound.set_volume(70)
            except OSError:
                print('충돌음을 불러오지 못해 음소거로 진행합니다.')
        if not Player.cached_images:
            # 각 프레임 왼쪽 위 기준으로 헬멧과 배달통이 움직이는 범위.
            Player.cached_images = {
                'side': load_rider_image('scooter_rider_animation_v1.png', self.animation_clips,
                                         ((88, 0, 178, 76), (0, 62, 91, 151))),
                'front': load_rider_image('scooter_rider_front_v1.png', self.vertical_clips['front'],
                                          ((27, 0, 145, 106),)),
                'rear': load_rider_image('scooter_rider_rear_v1.png', self.vertical_clips['rear'],
                                         ((38, 0, 108, 60), (32, 86, 115, 161))),
            }
        self.images = Player.cached_images
        for image in self.images.values():
            image.opacify(1.0)
        self.view = 'side'
        self.animation = 'idle'
        self.animation_elapsed = 0.0
        self.face_dir = 1
        self.travel_x, self.travel_y = 1, 0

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

    def animate(self, state, frame_time):
        if self.animation != state:
            self.animation = state
            self.animation_elapsed = 0.0
        else:
            self.animation_elapsed += frame_time

    def take_hit(self, other_bounds=None):
        if self.invulnerability_time > 0:
            return
        self.durability = max(0, self.durability - 1)
        self.collision_time = self.collision_duration
        self.invulnerability_time = self.invulnerability_duration
        self.animate('impact', 0.0)
        if self.audio is not None:
            self.audio.play('rider_crash')
        elif self.crash_sound:
            self.crash_sound.play()
        # 정차 중 뒤에서 부딪혀도 실제로 닿은 쪽에 불꽃이 튄다.
        if other_bounds is not None:
            left, bottom, right, top = other_bounds
            self.impact_point = (max(left, min(self.x, right)), max(bottom, min(self.y, top)))
        else:
            self.impact_point = (self.x + self.travel_x * 12, self.y + self.travel_y * 12)

    def advance_impact(self, frame_time):
        self.collision_time = max(0, self.collision_time - frame_time)
        self.animate('impact' if self.collision_time > 0 else 'idle', frame_time)

    def shake_offset(self):
        # 0.15초 동안만 진폭을 줄인다. 실제 좌표와 충돌 박스는 그대로 둔다.
        offsets = ((3, -2), (-3, 2), (2, 1), (-2, -1), (1, -1), (-1, 0))
        elapsed = round(self.collision_duration - self.collision_time, 6)
        step = int(elapsed * 40)
        return offsets[step] if step < len(offsets) else (0, 0)

    def face_motion(self, dx, dy):
        if dx == 0 and dy == 0:
            return
        self.travel_x, self.travel_y = dx, dy
        if abs(dx) >= abs(dy):
            self.view = 'side'
            self.face_dir = 1 if dx > 0 else -1
        else:
            self.view = 'rear' if dy > 0 else 'front'

    def read_direction(self):
        if hasattr(pico, 'window'):
            state = SDL_GetKeyboardState(None)
            dx = int(bool(state[SDL_SCANCODE_RIGHT])) - int(bool(state[SDL_SCANCODE_LEFT]))
            dy = int(bool(state[SDL_SCANCODE_UP])) - int(bool(state[SDL_SCANCODE_DOWN]))
            return dx, dy
        dx = int(SDLK_RIGHT in self.keys) - int(SDLK_LEFT in self.keys)
        dy = int(SDLK_UP in self.keys) - int(SDLK_DOWN in self.keys)
        return dx, dy

    def update(self, frame_time):
        self.invulnerability_time = max(0.0, self.invulnerability_time - frame_time)
        if self.collision_time > 0:
            self.advance_impact(frame_time)
            return
        dx, dy = self.read_direction()
        if dx and dy:
            dx *= 0.7071
            dy *= 0.7071
        self.face_motion(dx, dy)
        half = self.size / 2
        raw_x = max(half, min(WIDTH - half, self.x + dx * self.speed * frame_time))
        raw_y = max(half, min(HEIGHT - half, self.y + dy * self.speed * frame_time))

        # 블록의 경계에서는 안으로 들어가지 않고 벽을 따라 움직일 수 있다.
        # 무적 중에도 고정 장애물은 막지만 추가 충돌 경직은 주지 않는다.
        barriers = (*self.blocks, *self.obstacles) if self.invulnerability_time > 0 else self.blocks
        next_x = self.x if any(overlaps(self.bounds(raw_x, self.y), block) for block in barriers) else raw_x
        next_y = self.y if any(overlaps(self.bounds(next_x, raw_y), block) for block in barriers) else raw_y

        if self.invulnerability_time == 0:
            candidate = self.bounds(next_x, next_y)
            for obstacle in self.obstacles:
                if overlaps(candidate, obstacle):
                    self.take_hit(obstacle)
                    return
            for car in self.cars:
                box = car.bounds()
                if overlaps(candidate, box):
                    self.take_hit(box)
                    return

        previous = self.x, self.y
        self.x, self.y = next_x, next_y
        self.animate('drive' if previous != (self.x, self.y) else 'idle', frame_time)

    def draw(self):
        if not self.visible:
            return
        clips = self.animation_clips if self.view == 'side' else self.vertical_clips[self.view]
        frames = clips[self.animation]
        frame = int(self.animation_elapsed / self.frame_duration[self.animation])
        if self.animation == 'impact':
            frame = min(frame, len(frames) - 1)
        else:
            frame %= len(frames)
        clip = frames[frame]
        flip = 'h' if self.view == 'side' and self.face_dir < 0 else ''
        width = round(32 * self.visual_scale)
        if self.view != 'side':
            width = min(width, round(32 * self.visual_scale * clip[2] / clip[3]))
        height = round(width * clip[3] / clip[2])
        # 배달원이 타면서 위로 커져도 바퀴가 닿는 위치는 고정한다.
        draw_y = self.y - round(24 * self.visual_scale) / 2 + height / 2
        if self.animation == 'impact':
            jolt = (2, -2, 0)[frame]
        else:
            self.draw_exhaust()
            jolt = 0
        # 경직이 끝난 뒤 무적 시간 동안에도 실루엣은 항상 보인다.
        opacity = 1.0
        if self.collision_time == 0 and self.invulnerability_time > 0:
            opacity = 0.8 + 0.2 * cos(tau * 4 * self.invulnerability_time)
        image = self.images[self.view]
        image.opacify(opacity)
        image.clip_composite_draw(
            *clip, 0, flip, self.x + jolt * self.travel_x,
            draw_y + jolt * self.travel_y, width, height)
        if self.collision_time > 0:
            self.draw_impact()

    def draw_puff(self, x, y, radius, alpha):
        x, y = round(x), round(y)
        draw_rectangle(x - radius, y - 1, x + radius, y,
                       118, 133, 142, alpha, filled=True)
        draw_rectangle(x - radius + 1, y, x + radius - 1, y + 2,
                       179, 197, 202, alpha, filled=True)
        draw_rectangle(x - 1, y + 2, x + 1, y + 3,
                       219, 232, 232, alpha, filled=True)

    def draw_exhaust(self):
        driving = self.animation == 'drive'
        if self.view == 'side':
            heading_x, heading_y = self.face_dir, 0
            tail_x, tail_y = self.x - 15 * heading_x, self.y - 6
        else:
            heading_x, heading_y = 0, 1 if self.view == 'rear' else -1
            tail_x, tail_y = self.x + 4, self.y - 10 * heading_y
        vx, vy = (self.travel_x, self.travel_y) if driving else (heading_x, heading_y)
        duration, distance = (0.25, 23) if driving else (0.55, 10)
        puff_count = 3 if driving else 2
        for index in range(puff_count):
            age = (self.animation_elapsed / duration + index / puff_count) % 1.0
            self.draw_puff(tail_x - vx * distance * age, tail_y + 7 * age - vy * distance * age,
                           2 + int(age * 3), round((220 if driving else 150) * (1 - age)))

        if driving:
            for index, offset in enumerate((-10, 10, 6)):
                age = (self.animation_elapsed / 0.22 + index / 3) % 1.0
                distance = 17 + 14 * age
                x = self.x - vx * distance - vy * offset
                y = self.y - vy * distance + vx * offset
                length = (12 if index < 2 else 7) * (1 - age * 0.5)
                draw_line(round(x), round(y), round(x - length * vx), round(y - length * vy),
                          *BLUE_ARROW[0][:3], round(245 * (1 - age)))

    def draw_impact(self):
        x, y = map(round, self.impact_point)
        age = 1 - self.collision_time / self.collision_duration
        if age < 0.28:
            size = 2 if age < 0.16 else 1
            for row, cells in enumerate(IMPACT_FLASH):
                for col, pixel in enumerate(cells):
                    if pixel != '.':
                        left, bottom = x + (col - 8) * size, y + (7 - row) * size
                        draw_rectangle(left, bottom, left + size - 1, bottom + size - 1,
                                       *FLASH_COLORS[pixel], filled=True)

        # 파편은 위로 튄 뒤 떨어지며 사라진다.
        alpha = round(255 * min(1, (1 - age) * 2))
        for dx, dy in ((-29, 13), (-19, 36), (-6, 43), (18, 32),
                       (33, 18), (27, -4), (7, -11), (-22, -3)):
            travel = 0.2 + age
            px = round(x + dx * travel)
            py = round(y + dy * travel - 33 * age ** 2)
            if age < 0.45:
                draw_line(px, py, px - dx // 5, py - dy // 5, 255, 163, 42, alpha)
            draw_rectangle(px - 1, py - 1, px + 1, py + 1, 223, 75, 27, alpha, filled=True)
            draw_rectangle(px - 1, py, px, py + 1, 255, 234, 125, alpha, filled=True)

    def draw_player_marker(self):
        y = round(self.y)
        gap_above = round(23 * self.visual_scale)
        marker_scale = self.visual_scale * 1.1
        vertical_stretch = 1.15
        if y + gap_above + arrow_height(marker_scale * vertical_stretch) <= HEIGHT:
            draw_arrow(self.x, y + gap_above, marker_scale, BLUE_ARROW,
                       vertical_stretch=vertical_stretch)
        else:
            draw_arrow(self.x, y - 18, marker_scale, BLUE_ARROW, down=False,
                       vertical_stretch=vertical_stretch)
