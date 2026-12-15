import os
from pathlib import Path

import pico2d.pico2d as pico
from sdl2 import (SDL_BLENDMODE_BLEND, SDL_Color, SDL_CreateRGBSurfaceWithFormat,
                  SDL_CreateTextureFromSurface, SDL_FreeSurface,
                  SDL_PIXELFORMAT_RGBA32, SDL_SetTextureBlendMode)
from sdl2.sdlttf import TTF_CloseFont, TTF_RenderUTF8_Blended

from city import ASSETS, WIDTH, HEIGHT, rectangle
from delivery import Deliveries
from hud import BORDER, PANEL, PANEL_EDGE, TEXT, GOLD, MINT, RED, format_cash, keycap, label
from markers import BLUE_ARROW, YELLOW_ARROW, draw_arrow


def find_guide_font():
    win_fonts = Path(os.getenv('WINDIR', 'C:/Windows')) / 'Fonts'
    pico_data = Path(os.getenv('PICO2D_DATA_PATH', ''))
    candidates = (
        ASSETS / 'malgunbd.ttf',
        ASSETS / 'font.ttf',
        win_fonts / 'malgunbd.ttf',
        win_fonts / 'malgun.ttf',
        win_fonts / 'gulim.ttc',
        win_fonts / 'batang.ttc',
        Path('/System/Library/Fonts/AppleSDGothicNeo.ttc'),
        Path('/System/Library/Fonts/Supplemental/AppleGothic.ttf'),
        Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'),
        Path('/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf'),
        Path('/usr/share/fonts/truetype/nanum/NanumGothic.ttf'),
        pico_data / 'ConsolaMalgun.ttf',
        pico_data / 'ConsolaMalgun.TTF',
    )
    return next((path for path in candidates if path.is_file()), None)


def empty_text_image():
    surface = SDL_CreateRGBSurfaceWithFormat(0, 1, 1, 32, SDL_PIXELFORMAT_RGBA32)
    if not surface:
        raise RuntimeError('Could not create fallback text surface')
    try:
        texture = SDL_CreateTextureFromSurface(pico.renderer, surface)
        if not texture:
            raise RuntimeError('Could not create fallback text texture')
        SDL_SetTextureBlendMode(texture, SDL_BLENDMODE_BLEND)
        return pico.Image(texture)
    finally:
        SDL_FreeSurface(surface)


class TextRenderer:
    def __init__(self):
        self.path = find_guide_font()
        self.fonts = {}

    def render(self, text, size, color):
        # 움직이는 도시 위에 같은 안내문을 그리므로 크기별 폰트를 재사용해 글자 이미지를 한 번만 만든다.
        if self.path is None:
            return empty_text_image()
        if size not in self.fonts:
            try:
                self.fonts[size] = pico.load_font(str(self.path), size)
            except OSError:
                self.path = None
                return empty_text_image()
        surface = TTF_RenderUTF8_Blended(self.fonts[size].font, text.encode('utf-8'), SDL_Color(*color))
        if not surface:
            return empty_text_image()
        try:
            texture = SDL_CreateTextureFromSurface(pico.renderer, surface)
            if not texture:
                return empty_text_image()
            return pico.Image(texture)
        finally:
            SDL_FreeSurface(surface)

    def close(self):
        for font in self.fonts.values():
            TTF_CloseFont(font.font)
        self.fonts.clear()


def guide_text(text, size, color):
    renderer = TextRenderer()
    try:
        return renderer.render(text, size, color)
    finally:
        renderer.close()


class RideGuide:
    def __init__(self, total):
        renderer = TextRenderer()
        try:
            make_text = renderer.render
            self.heading = make_text('배달 안내', 30, TEXT)
            self.rider = make_text('파란 화살표  ·  내 오토바이', 23, BLUE_ARROW[0])
            self.steer = make_text('방향키로 오토바이를 운전하세요.', 20, TEXT)
            self.stops = make_text(f'노란 화살표  ·  배달지 {total}곳', 23, GOLD[2])
            self.deliver = make_text('노란 칸을 지나면 배달 완료! 순서는 자유예요.', 20, TEXT)
            self.pay = make_text('배달료와 보너스', 20, MINT[2])
            self.fines = make_text('페널티', 20, RED[2])
            self.pay_rows = (
                (make_text('기본 배달료', 18, TEXT), Deliveries.payout),
                (make_text(f'구간별 {Deliveries.fast_limit}초 이내', 18, TEXT), Deliveries.fast_bonus),
                (make_text('구간별 무사고', 18, TEXT), Deliveries.safe_bonus),
            )
            self.fine_rows = (
                (make_text('신호 위반', 18, TEXT), -Deliveries.signal_fine),
                (make_text('차량·장애물 충돌', 18, TEXT), -Deliveries.crash_fine),
                (make_text('보행자 충돌', 18, TEXT), -Deliveries.pedestrian_fine),
            )
            self.start = make_text('출발', 21, TEXT)
        finally:
            renderer.close()

    @staticmethod
    def draw_rates(left, top, heading, rows, color):
        right = left + 304
        rectangle((left, top - 152, right, top), BORDER)
        heading.draw(left + 18 + heading.w // 2, top - 23)
        rectangle((left + 18, top - 45, right - 18, top - 44), PANEL_EDGE)
        for i, (name, amount) in enumerate(rows):
            row_y = top - 66 - 32 * i
            name.draw(left + 18 + name.w // 2, row_y)
            cash = format_cash(amount, show_plus=True)
            label(cash, right - 18 - len(cash) * 6, row_y - 7, color)

    def draw(self, player):
        x, y = WIDTH // 2, HEIGHT // 2 + 80
        left, right = x - 330, x + 330
        bottom, top = y - 354, y + 194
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

        self.draw_rates(left + 22, y - 112, self.pay, self.pay_rows, MINT[2])
        self.draw_rates(x + 4, y - 112, self.fines, self.fine_rows, RED[2])
        keycap('SPACE', x - 27, bottom + 41, GOLD[2])
        self.start.draw(x + 43, bottom + 49)
