import os
from pathlib import Path

import pico2d.pico2d as pico
from sdl2 import SDL_Color, SDL_CreateTextureFromSurface, SDL_FreeSurface
from sdl2.sdlttf import TTF_CloseFont, TTF_RenderUTF8_Blended

from city import WIDTH, HEIGHT, rectangle
from hud import BORDER, PANEL, PANEL_EDGE, TEXT, GOLD, keycap
from markers import BLUE_ARROW, YELLOW_ARROW, draw_arrow


def guide_text(text, size, color):
    # 움직이는 도시 위에 같은 안내문을 그리므로 글자 이미지는 한 번만 만든다.
    fonts = Path(os.getenv('WINDIR', 'C:/Windows')) / 'Fonts'
    path = fonts / 'malgunbd.ttf'
    if not path.exists():
        path = fonts / 'gulim.ttc'
    font = pico.load_font(str(path), size)
    try:
        surface = TTF_RenderUTF8_Blended(font.font, text.encode('utf-8'), SDL_Color(*color))
        try:
            return pico.Image(SDL_CreateTextureFromSurface(pico.renderer, surface))
        finally:
            SDL_FreeSurface(surface)
    finally:
        TTF_CloseFont(font.font)


class RideGuide:
    def __init__(self, total):
        self.heading = guide_text('배달 안내', 30, TEXT)
        self.rider = guide_text('파란 화살표  ·  내 오토바이', 23, BLUE_ARROW[0])
        self.steer = guide_text('방향키로 오토바이를 운전하세요.', 20, TEXT)
        self.stops = guide_text(f'노란 화살표  ·  배달지 {total}곳', 23, GOLD[2])
        self.deliver = guide_text('노란 칸을 지나면 배달 완료! 순서는 자유예요.', 20, TEXT)
        self.start = guide_text('출발', 21, TEXT)

    def draw(self, player):
        x, y = WIDTH // 2, HEIGHT // 2
        left, right = x - 330, x + 330
        bottom, top = y - 194, y + 194
        rectangle((0, 0, WIDTH, HEIGHT), (9, 15, 27, 150))
        for inset, color in ((0, BORDER), (4, PANEL_EDGE), (6, PANEL)):
            rectangle((left + inset, bottom + 10, right - inset, top - 10), color)
            rectangle((left + 10, bottom + inset, right - 10, top - inset), color)
        rectangle((left + 10, top - 10, right - 10, top - 6), GOLD[1])
        self.heading.draw(x, y + 147)
        for side in (-1, 1):
            for i in range(16):
                px = x + side * (95 + i * 8)
                py = y + 139 + i % 2 * 8
                rectangle((px - 4, py, px + 3, py + 7), PANEL_EDGE)

        icon_x = left + 83
        for row, heading, message in ((y + 57, self.rider, self.steer),
                                      (y - 53, self.stops, self.deliver)):
            rectangle((left + 22, row - 51, right - 22, row + 51), BORDER)
            rectangle((icon_x - 47, row - 41, icon_x + 47, row + 41), (49, 60, 75, 255))
            heading.draw(left + 151 + heading.w // 2, row + 19)
            message.draw(left + 151 + message.w // 2, row - 17)

        # 실제 주행에 쓰는 오토바이와 화살표를 그대로 보여 준다.
        draw_arrow(icon_x, y + 65, 1.15, BLUE_ARROW)
        clip = player.animation_clips['idle'][0]
        player.images['side'].clip_draw(*clip, icon_x, y + 40, 48, 42)
        draw_arrow(icon_x, y - 59, 1.45, YELLOW_ARROW)
        rectangle((icon_x - 24, y - 84, icon_x + 24, y - 64), GOLD[2])
        rectangle((icon_x - 22, y - 82, icon_x + 22, y - 66), (122, 97, 43, 255))

        keycap('SPACE', x - 27, y - 153, GOLD[2])
        self.start.draw(x + 43, y - 145)
