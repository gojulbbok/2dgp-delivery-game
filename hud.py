from city import HEIGHT, WIDTH, rectangle
from title_screen import TITLE, centered_letters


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
    '%': (5, 1, 2, 4, 5), ',': (0, 0, 0, 2, 4), ':': (0, 2, 0, 2, 0),
    'C': (7, 4, 4, 4, 7), 'H': (5, 5, 7, 5, 5),
    'M': (5, 7, 7, 5, 5), 'S': (7, 4, 7, 1, 7),
    'F': (7, 4, 6, 4, 4), 'P': (7, 5, 7, 4, 4),
    'O': (7, 5, 5, 5, 7), 'X': (5, 5, 2, 5, 5), '$': (3, 6, 7, 3, 6),
    ' ': (0, 0, 0, 0, 0), '-': (0, 0, 7, 0, 0),
    '+': (0, 2, 7, 2, 0), '!': (2, 2, 2, 0, 2),
}

BORDER = (14, 19, 28, 255)
PANEL = (34, 43, 54, 255)
PANEL_EDGE = (87, 101, 119, 255)
TEXT = (240, 246, 250, 255)
GOLD = ((189, 119, 35, 255), (245, 181, 67, 255), (255, 226, 121, 255))
PINK = ((144, 49, 78, 255), (227, 78, 111, 255), (255, 153, 165, 255))
HIT_RED = ((172, 17, 40, 255), (255, 38, 45, 255), (255, 230, 200, 255))
MINT = ((33, 112, 78, 255), (72, 195, 134, 255), (171, 249, 195, 255))
ALERT = ((133, 52, 39, 255), (239, 103, 54, 255), (255, 190, 108, 255))
PANEL_WIDTH = 194
HUD_SCALE = 1.15


def draw_pixel_text(text, x, y, color, paint):
    for index, char in enumerate(text):
        left = x + index * 8
        for row, bits in enumerate(GLYPHS[char]):
            bottom = y + (4 - row) * 2
            for col in range(3):
                if bits & (4 >> col):
                    paint((left + col * 2, bottom, left + col * 2 + 2, bottom + 2), color)


def draw_icon(x, y, rows, color, highlight, paint):
    for row, cells in enumerate(rows):
        bottom = y + (len(rows) - 1 - row) * 2
        for col, cell in enumerate(cells):
            if cell != '.':
                left = x + col * 2
                paint((left, bottom, left + 2, bottom + 2), highlight if cell == '+' else color)


def draw_panel(x, label, value, current, total, palette, icon, continuous=False, *, opacity=1.0):
    top = HEIGHT - 9
    y = top - 41

    def paint(box, color):
        left, bottom, right, box_top = box
        rectangle((x + round((left - x) * HUD_SCALE), top + round((bottom - top) * HUD_SCALE),
                   x + round((right - x) * HUD_SCALE), top + round((box_top - top) * HUD_SCALE)),
                  (*color[:3], round(color[3] * opacity)))
    shadow, color, highlight = palette
    paint((x + 3, y - 3, x + PANEL_WIDTH + 3, y + 38), (12, 16, 23, 170))
    paint((x, y, x + PANEL_WIDTH, y + 41), BORDER)
    paint((x + 2, y + 2, x + PANEL_WIDTH - 2, y + 39), PANEL)
    paint((x + 3, y + 37, x + PANEL_WIDTH - 3, y + 39), PANEL_EDGE)
    paint((x + 6, y + 7, x + 31, y + 34), BORDER)
    draw_icon(x + 10, y + 12, icon, color, highlight, paint)
    draw_pixel_text(label, x + 38, y + 24, highlight, paint)
    if total:
        draw_pixel_text(value, x + PANEL_WIDTH - 9 - len(value) * 8, y + 24, TEXT, paint)

    if total == 0:
        draw_pixel_text(value, x + 38, y + 7, TEXT, paint)
        return

    left, right = x + 38, x + PANEL_WIDTH - 8
    paint((left, y + 6, right, y + 19), BORDER)
    if continuous:
        paint((left + 2, y + 8, right - 2, y + 17), (57, 66, 79, 255))
        end = left + 2 + round((right - left - 4) * current / total)
        if end > left + 2:
            paint((left + 2, y + 8, end, y + 17), shadow)
            paint((left + 2, y + 10, end, y + 16), color)
            paint((left + 2, y + 15, end, y + 17), highlight)
        return

    width = (right - left - 4) // total
    for index in range(total):
        start = left + 2 + width * index
        end = start + width - 2
        if index < current:
            paint((start, y + 8, end, y + 17), shadow)
            paint((start, y + 10, end, y + 16), color)
            paint((start, y + 15, end, y + 17), highlight)
        else:
            paint((start, y + 8, end, y + 17), (57, 66, 79, 255))
            paint((start, y + 15, end, y + 17), (73, 83, 96, 255))


def draw_stopwatch(elapsed_time, opacity):
    minutes, seconds = divmod(int(elapsed_time), 60)
    text = f'{minutes:02d}:{seconds:02d}'
    scale = 2
    left = (WIDTH - (8 * len(text) - 2) * scale) // 2
    bottom = HEIGHT - 41
    alpha = round(255 * opacity)

    def paint(box, color):
        x1, y1, x2, y2 = box
        rectangle((left + x1 * scale, bottom + y1 * scale,
                   left + x2 * scale, bottom + y2 * scale), color)

    draw_pixel_text(text, 1, -1, (12, 16, 23, alpha), paint)
    draw_pixel_text(text, 0, 0, (255, 255, 255, alpha), paint)


def draw_outlined_text(text, x, y, fill, alpha, scale=1.5):
    def paint(box, color):
        left, bottom, right, top = (round(value * scale) for value in box)
        margin = 2 if color == BORDER else 0
        rectangle((x + left - margin, y + bottom - margin,
                   x + right - 1 + margin, y + top - 1 + margin), (*color[:3], alpha))

    draw_pixel_text(text, 0, 0, BORDER, paint)
    draw_pixel_text(text, 0, 0, fill, paint)


def draw_damage_number(player):
    # 화살표 옆으로 띄우고 상단 HUD 근처에서는 아래로 보낸다.
    age = 1 - player.collision_time / player.collision_duration
    x = round(player.x) + (21 if player.x < WIDTH - 50 else -43)
    y = round(player.y + (18 if player.y < HEIGHT - 125 else -49) + 22 * age)
    alpha = round(255 * min(1, (1 - age) * 4))
    draw_outlined_text('-1', x, y, (255, 88, 96, 255), alpha)


def draw_delivery_rewards(deliveries):
    for x, y, elapsed in deliveries.rewards:
        age = elapsed / deliveries.reward_duration
        alpha = round(255 * min(1, (1 - age) * 4))
        # 위쪽 도로에서는 HUD 아래, 나머지는 파란 화살표 위에 띄운다.
        x = max(58, min(WIDTH - 58, x))
        y += -88 if y > HEIGHT - 190 else 70
        y += round(21 * (1 - (1 - age) ** 3))

        # 체크 표시의 짧은 획부터 차례대로 그린다.
        check = ((0, 3), (1, 2), (2, 1), (3, 0), (4, 1),
                 (5, 2), (6, 3), (7, 4), (8, 5), (9, 6))
        for margin, color in ((2, BORDER), (0, (62, 252, 146, 255))):
            for dx, dy in check[:4 + int(elapsed * 60)]:
                left, bottom = x - 49 + dx * 2, y + 19 + dy * 2
                rectangle((left - margin, bottom - margin, left + 3 + margin, bottom + 3 + margin),
                          (*color[:3], alpha))
        draw_outlined_text('DELIVERY!', x - 21, y + 21, MINT[2], alpha, scale=1)
        amount = f'+$ {deliveries.payout:,}'
        draw_outlined_text(amount, x - (len(amount) * 12 - 3) // 2, y, GOLD[2], alpha)


def draw_game_hud(player, deliveries, road_rules, *, elapsed_time=0.0, opacity=1.0):
    percent = deliveries.completed * 100 // deliveries.total
    package = ('.+++++.', '+++++++', '##++###', '##++###',
               '#######', '#######', '.#####.')
    heart = ('.++..++.', '+##++##+', '########', '########',
             '.######.', '..####..', '...##...')
    draw_panel(10, 'DELIVERY', f'{percent}/100%', deliveries.completed, deliveries.total,
               GOLD, package, opacity=opacity)
    banknote = ('.......', '.+++++.', '++###++', '+#++##+', '++###++',
                '.+++++.', '.......')
    warning = ('...+...', '..+++..', '..+#+..', '.++#++.', '.+++++.',
               '+++#+++', '+++++++')
    panel_step = round(PANEL_WIDTH * HUD_SCALE) + 10
    right = WIDTH - panel_step
    draw_panel(10 + panel_step, 'CASH', f'$ {deliveries.displayed_cash:,}', 0, 0,
               MINT, banknote, opacity=opacity)
    draw_stopwatch(elapsed_time, opacity)
    heat = round(road_rules.crime)
    draw_panel(right - panel_step, 'CRIME', f'{heat}/{road_rules.max_crime}',
               road_rules.crime, road_rules.max_crime, ALERT, warning, continuous=True, opacity=opacity)
    hit_elapsed = player.collision_duration - player.collision_time
    hit_flash = player.collision_time > 0 and int(hit_elapsed * 8) % 2 == 0
    durability_palette = HIT_RED if hit_flash else PINK
    draw_panel(right, 'DURABILITY',
               f'{player.durability}/{player.max_durability}',
               player.durability, player.max_durability, durability_palette, heart, opacity=opacity)


def label(text, x, y, color, pixel=2):
    for left, bottom, _ in centered_letters(text, y, pixel, x):
        rectangle((left, bottom, left + pixel - 1, bottom + pixel - 1), color)


def keycap(key, x, y, color):
    half = 7 + len(key) * 6
    rectangle((x - half, y - 5, x + half, y + 18), (*PANEL_EDGE[:3], color[3]))
    rectangle((x - half, y - 2, x + half, y + 18), color)
    label(key, x, y + 1, (*BORDER[:3], color[3]))


def draw_controls(total, opacity):
    x = WIDTH // 2
    y = 32
    alpha = round(255 * opacity)
    white = (*TEXT[:3], alpha)
    rectangle((x - 235, y - 14, x + 235, y + 28), (*BORDER[:3], round(233 * opacity)))
    for i, key in enumerate('<^v>'):
        keycap(key, x - 205 + 30 * i, y, white)
    label('MOVE', x - 65, y + 1, white)
    rectangle((x - 20, y - 3, x - 19, y + 18), (*PANEL_EDGE[:3], alpha))
    label(f'DELIVER TO {total} STOPS', x + 105, y + 1, (*GOLD[2][:3], alpha))


def format_time(time_cs):
    if time_cs is None:
        return '--:--.--'
    minutes, remainder = divmod(time_cs, 6000)
    seconds, fraction = divmod(remainder, 100)
    return f'{minutes:02d}:{seconds:02d}.{fraction:02d}'


def draw_game_result(deliveries, completed, time_cs, crashes, best, new_best):
    x, y = WIDTH // 2, HEIGHT // 2
    left, right = x - 256, x + 256
    bottom, top = y - 180, y + 180
    title = 'ROUTE CLEAR' if completed else 'DELIVERY FAILED'
    accent = MINT if completed else PINK

    rectangle((0, 0, WIDTH, HEIGHT), (9, 15, 27, 167))
    # 계단 모양 모서리와 체크무늬로 결승선을 표현한다.
    for inset, color in ((0, BORDER), (4, PANEL_EDGE), (6, PANEL)):
        rectangle((left + inset, bottom + 10, right - inset, top - 10), color)
        rectangle((left + 10, bottom + inset, right - 10, top - inset), color)
    rectangle((left + 10, top - 10, right - 10, top - 6), accent[1])
    for side in (-1, 1):
        for i in range(16):
            px = x + side * (105 + i * 8)
            py = top - 42 + i % 2 * 8
            rectangle((px - 4, py, px + 3, py + 7), PANEL_EDGE)
    label(TITLE, x, top - 41, GOLD[2])
    for px, py, row in centered_letters(title, top - 98, 5):
        rectangle((px + 2, py - 4, px + 6, py), BORDER)
        rectangle((px, py, px + 4, py + 4), accent[2] if row < 4 else accent[1])

    rectangle((left + 18, y - 21, right - 18, y + 63), BORDER)
    rectangle((x, y - 8, x + 1, y + 50), PANEL_EDGE)
    label('TIME', x - 119, y + 35, TEXT)
    label(format_time(time_cs), x - 119, y - 7, TEXT, 4)
    record_label = 'NEW BEST' if new_best else 'BEST'
    if not best.saved:
        record_label = 'BEST / NOT SAVED'
    label(record_label, x + 119, y + 35, GOLD[2])
    label(format_time(best.value), x + 119, y - 7, GOLD[2], 4)

    stats = (('DELIVERIES', f'{deliveries.completed}/{deliveries.total}', GOLD[2]),
             ('CASH', f'$ {deliveries.earned:,}', MINT[2]),
             ('CRASHES', str(crashes), PINK[2]))
    for i, (name, value, color) in enumerate(stats):
        cx = x + (i - 1) * 158
        label(name, cx, y - 58, color)
        label(value, cx, y - 94, TEXT, 3)

    rectangle((left + 18, y - 114, right - 18, y - 113), PANEL_EDGE)
    keycap('R', x - 135, bottom + 24, MINT[2])
    label('RESTART', x - 65, bottom + 25, TEXT)
    keycap('ESC', x + 55, bottom + 24, TEXT)
    label('EXIT', x + 123, bottom + 25, TEXT)
