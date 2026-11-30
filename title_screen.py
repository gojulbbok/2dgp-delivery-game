from city import HEIGHT, WIDTH, rectangle


TITLE = 'CURBSIDE RUSH'

# 5x7 비트맵 글자. 각 행에서 켜진 비트만 사각형으로 그린다.
GLYPHS = {
    'A': (14, 17, 17, 31, 17, 17, 17),
    'B': (30, 17, 17, 30, 17, 17, 30),
    'C': (15, 16, 16, 16, 16, 16, 15),
    'D': (30, 17, 17, 17, 17, 17, 30),
    'E': (31, 16, 16, 30, 16, 16, 31),
    'H': (17, 17, 17, 31, 17, 17, 17),
    'I': (31, 4, 4, 4, 4, 4, 31),
    'K': (17, 18, 20, 24, 20, 18, 17),
    'N': (17, 25, 25, 21, 19, 19, 17),
    'P': (30, 17, 17, 30, 16, 16, 16),
    'R': (30, 17, 17, 30, 20, 18, 17),
    'S': (15, 16, 16, 14, 1, 1, 30),
    'U': (17, 17, 17, 17, 17, 17, 14),
    'Y': (17, 17, 10, 4, 4, 4, 4),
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
    rectangle((0, 0, WIDTH, HEIGHT), (12, 23, 40, 124))

    top_word, bottom_word = TITLE.split()
    draw_title_word(top_word, 437, 12, GOLD_ROWS, AMBER)
    draw_title_word(bottom_word, 252, 20, BLUE_ROWS, TEAL)

    pixel = 3
    prompt = list(centered_letters('PRESS ANY KEY', 172, pixel))
    for x, y, _ in prompt:
        rectangle((x - 1, y - 2, x + pixel + 1, y + pixel + 1), INK)
    for x, y, _ in prompt:
        rectangle((x, y, x + pixel, y + pixel), (255, 255, 255, 255))
