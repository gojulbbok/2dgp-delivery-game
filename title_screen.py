from city import HEIGHT, WIDTH, rectangle


TITLE = 'CURBSIDE RUSH'

# 5x7 비트맵 글자. 각 행에서 켜진 비트만 사각형으로 그린다.
GLYPHS = {
    'B': (30, 17, 17, 30, 17, 17, 30),
    'C': (15, 16, 16, 16, 16, 16, 15),
    'D': (30, 17, 17, 17, 17, 17, 30),
    'E': (31, 16, 16, 30, 16, 16, 31),
    'H': (17, 17, 17, 31, 17, 17, 17),
    'I': (31, 4, 4, 4, 4, 4, 31),
    'N': (17, 25, 25, 21, 19, 19, 17),
    'P': (30, 17, 17, 30, 16, 16, 16),
    'R': (30, 17, 17, 30, 20, 18, 17),
    'S': (15, 16, 16, 14, 1, 1, 30),
    'T': (31, 4, 4, 4, 4, 4, 4),
    'U': (17, 17, 17, 17, 17, 17, 14),
    ' ': (0, 0, 0, 0, 0, 0, 0),
}

INK = (9, 15, 23, 255)
AMBER = (140, 69, 41, 255)
TEAL = (19, 87, 104, 255)
GOLD_ROWS = (
    (255, 246, 197, 255), (255, 230, 149, 255), (255, 217, 113, 255),
    (255, 202, 88, 255), (250, 183, 75, 255), (238, 163, 64, 255), (226, 141, 52, 255),
)
BLUE_ROWS = (
    (224, 255, 251, 255), (181, 249, 243, 255), (135, 237, 234, 255),
    (99, 224, 230, 255), (67, 204, 220, 255), (49, 183, 205, 255), (39, 161, 187, 255),
)


def centered_letters(text, bottom, pixel):
    width = (len(text) * 6 - 1) * pixel
    left = (WIDTH - width) // 2
    for index, char in enumerate(text):
        for row, bits in enumerate(GLYPHS[char]):
            for column in range(5):
                if bits & (16 >> column):
                    yield left + (index * 6 + column) * pixel, bottom + (6 - row) * pixel, row


def draw_title_word(word, bottom, pixel, colors, side_color):
    cells = list(centered_letters(word, bottom, pixel))
    for x, y, _ in cells:
        rectangle((x - 3, y - 10, x + pixel + 11, y + pixel + 2), INK)
    for x, y, _ in cells:
        rectangle((x + 5, y - 5, x + pixel + 5, y + pixel - 5), side_color)
    for x, y, _ in cells:
        rectangle((x - 3, y - 3, x + pixel + 3, y + pixel + 3), INK)
    for x, y, row in cells:
        rectangle((x, y, x + pixel, y + pixel), colors[row])


def draw_title_screen():
    rectangle((0, 0, WIDTH, HEIGHT), (8, 18, 35, 175))
    # 중심 패널의 외곽 모서리를 한 단계 잘라 픽셀 테두리를 만든다.
    rectangle((318, 115, 970, 588), (6, 10, 17, 210))
    rectangle((308, 134, 972, 578), (66, 102, 119, 255))
    rectangle((318, 124, 962, 588), (66, 102, 119, 255))
    rectangle((312, 136, 968, 576), (12, 26, 43, 241))
    rectangle((320, 128, 960, 584), (12, 26, 43, 255))
    rectangle((333, 561, 947, 564), (38, 65, 83, 255))

    top_word, bottom_word = TITLE.split()
    draw_title_word(top_word, 437, 12, GOLD_ROWS, AMBER)
    draw_title_word(bottom_word, 252, 20, BLUE_ROWS, TEAL)

    # 차선 표시를 닮은 짧은 선으로 양쪽 여백의 균형을 맞춘다.
    for x in (343, 375, 877, 909):
        rectangle((x, 310, x + 24, 314), (43, 84, 104, 255))

    rectangle((499, 148, 785, 206), INK)
    rectangle((494, 154, 786, 211), (35, 108, 126, 255))
    rectangle((497, 159, 783, 208), (40, 74, 91, 255))
    rectangle((497, 205, 783, 208), (77, 131, 144, 255))
    for x, y, _ in centered_letters('PRESS ENTER', 172, 3):
        rectangle((x, y, x + 3, y + 3), (229, 250, 250, 255))
