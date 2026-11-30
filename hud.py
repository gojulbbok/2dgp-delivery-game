from city import HEIGHT, WIDTH, rectangle


GLYPHS = {
    '0': (7, 5, 5, 5, 7), '1': (2, 6, 2, 2, 7),
    '2': (7, 1, 7, 4, 7), '3': (7, 1, 7, 1, 7),
    '4': (5, 5, 7, 1, 1), '5': (7, 4, 7, 1, 7),
    '6': (7, 4, 7, 5, 7), '7': (7, 1, 2, 2, 2),
    '8': (7, 5, 7, 5, 7), '9': (7, 5, 7, 1, 7),
    'A': (2, 5, 7, 5, 5), 'B': (6, 5, 6, 5, 6),
    'D': (6, 5, 5, 5, 6), 'E': (7, 4, 6, 4, 7),
    'I': (7, 2, 2, 2, 7), 'L': (4, 4, 4, 4, 7),
    'R': (6, 5, 6, 5, 5), 'T': (7, 2, 2, 2, 2),
    'U': (5, 5, 5, 5, 7), 'V': (5, 5, 5, 5, 2),
    'Y': (5, 5, 2, 2, 2), '/': (1, 1, 2, 4, 4),
    '%': (5, 1, 2, 4, 5),
}

BORDER = (14, 19, 28, 255)
PANEL = (34, 43, 54, 255)
PANEL_EDGE = (87, 101, 119, 255)
TEXT = (240, 246, 250, 255)
GOLD = ((189, 119, 35, 255), (245, 181, 67, 255), (255, 226, 121, 255))
PINK = ((144, 49, 78, 255), (227, 78, 111, 255), (255, 153, 165, 255))
PANEL_WIDTH = 194


def draw_pixel_text(text, x, y, color):
    for index, char in enumerate(text):
        left = x + index * 8
        for row, bits in enumerate(GLYPHS[char]):
            bottom = y + (4 - row) * 2
            for col in range(3):
                if bits & (4 >> col):
                    rectangle((left + col * 2, bottom, left + col * 2 + 2, bottom + 2), color)


def draw_icon(x, y, rows, color, highlight):
    for row, cells in enumerate(rows):
        bottom = y + (len(rows) - 1 - row) * 2
        for col, cell in enumerate(cells):
            if cell != '.':
                left = x + col * 2
                rectangle((left, bottom, left + 2, bottom + 2), highlight if cell == '+' else color)


def draw_panel(x, label, value, current, total, palette, icon):
    y = HEIGHT - 50
    shadow, color, highlight = palette
    rectangle((x + 3, y - 3, x + PANEL_WIDTH + 3, y + 38), (12, 16, 23, 170))
    rectangle((x, y, x + PANEL_WIDTH, y + 41), BORDER)
    rectangle((x + 2, y + 2, x + PANEL_WIDTH - 2, y + 39), PANEL)
    rectangle((x + 3, y + 37, x + PANEL_WIDTH - 3, y + 39), PANEL_EDGE)
    rectangle((x + 6, y + 7, x + 31, y + 34), BORDER)
    draw_icon(x + 10, y + 12, icon, color, highlight)
    draw_pixel_text(label, x + 38, y + 24, highlight)
    draw_pixel_text(value, x + PANEL_WIDTH - 9 - len(value) * 8, y + 24, TEXT)

    left, right = x + 38, x + PANEL_WIDTH - 8
    rectangle((left, y + 6, right, y + 19), BORDER)
    width = (right - left - 4) // total
    for index in range(total):
        start = left + 2 + width * index
        end = start + width - 2
        if index < current:
            rectangle((start, y + 8, end, y + 17), shadow)
            rectangle((start, y + 10, end, y + 16), color)
            rectangle((start, y + 15, end, y + 17), highlight)
        else:
            rectangle((start, y + 8, end, y + 17), (57, 66, 79, 255))
            rectangle((start, y + 15, end, y + 17), (73, 83, 96, 255))


def draw_game_hud(player, deliveries):
    percent = deliveries.completed * 100 // deliveries.total
    package = ('.+++++.', '+++++++', '##++###', '##++###',
               '#######', '#######', '.#####.')
    heart = ('.++..++.', '+##++##+', '########', '########',
             '.######.', '..####..', '...##...')
    draw_panel(10, 'DELIVERY', f'{percent}/100%', deliveries.completed, deliveries.total,
               GOLD, package)
    draw_panel(WIDTH - PANEL_WIDTH - 10, 'DURABILITY',
               f'{player.durability}/{player.max_durability}',
               player.durability, player.max_durability, PINK, heart)
