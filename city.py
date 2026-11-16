from pathlib import Path
from pico2d import draw_rectangle, load_image
from sdl2 import SDL_SetTextureAlphaMod, SDL_SetTextureBlendMode, SDL_BLENDMODE_BLEND

WIDTH, HEIGHT = 1280, 720
ASSETS = Path(__file__).resolve().parent / 'assets'


def rectangle(box, color):
    draw_rectangle(*box, *color, filled=True)


def overlaps(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


class City:
    def __init__(self):
        # 각 블록을 세로 대로 세 개로 나누고, 보이는 초록 영역을 충돌 경계로 사용한다.
        self.blocks = [(left, y, right, y + 105)
                       for y in (0, 205, 410, 615)
                       for left, right in ((0, 120), (210, 595),
                                           (685, 1070), (1160, WIDTH))]
        self.obstacles = [(290, 176, 325, 198), (450, 150, 480, 170),
                          (760, 165, 790, 185), (960, 135, 990, 155),
                          (300, 340, 330, 360), (470, 370, 500, 390),
                          (760, 330, 790, 350), (920, 350, 955, 372),
                          (310, 545, 340, 565), (420, 525, 455, 547),
                          (780, 570, 810, 590), (960, 535, 990, 555)]

    def update(self, frame_time):
        pass

    def draw(self):
        rectangle((0, 0, WIDTH, HEIGHT), (63, 70, 76, 255))
        # 끊어진 차선으로 도로의 방향을 표시한다.
        for x in (165, 640, 1115):
            for y in range(0, HEIGHT, 45):
                rectangle((x - 1, y, x + 1, min(y + 20, HEIGHT)), (185, 185, 167, 255))
        for y in (155, 360, 565):
            for x in range(0, WIDTH, 48):
                rectangle((x, y - 1, min(x + 22, WIDTH), y + 1), (185, 185, 167, 255))
        for block in self.blocks:
            rectangle(block, (132, 145, 132, 255))
        for box in self.obstacles:
            rectangle(box, (242, 163, 71, 255))


class Building:
    image = None

    def __init__(self, box, player, block_area):
        self.box = box
        self.player = player
        self.block_area = block_area
        if Building.image is None:
            Building.image = load_image(str(ASSETS / 'building_side.png'))
            # 이미지 텍스처 자체에도 혼합을 켜야 알파값이 화면에 반영된다.
            SDL_SetTextureBlendMode(Building.image.texture, SDL_BLENDMODE_BLEND)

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
            alpha = 255 if behind else 150
        x1, y1, x2, y2 = self.box
        SDL_SetTextureAlphaMod(self.image.texture, alpha)
        self.image.draw((x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1)
