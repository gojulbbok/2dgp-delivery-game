from city import HEIGHT, WIDTH, rectangle
from police import PoliceCar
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
RED = ((131, 21, 45, 255), (211, 31, 57, 255), (255, 116, 119, 255))
EMPTY = ((43, 52, 68, 255), (57, 66, 82, 255), (78, 91, 107, 255))
PANEL_WIDTH = 224
PANEL_Y = HEIGHT - 56


# 아이콘의 1, 2, 3은 각 팔레트의 그림자, 기본색, 밝은색이다.
PACKAGE = (
    '..33311333..', '.3333113333.', '333331133333', '111113311111',
    '222223322221', '222223322221', '222222222221', '223332222221',
    '223332222221', '222222222221', '111111111111',
)
BANKNOTE = (
    '333333333333', '322222222223', '321233332123', '322332233223',
    '322332233223', '321233332123', '322222222223', '333333333333',
    '............', '.2222222222.', '..11111111..',
)
WARNING = (
    '.....33.....', '....3333....', '....3223....', '...32..23...',
    '...32..23...', '..322..223..', '..322..223..', '.3222222223.',
    '.3222..2223.', '322222222223', '111111111111',
)
HEART = (
    '.3333..3333.', '332223322223', '233222222222', '232222222221',
    '222222222221', '.2222222221.', '..22222221..', '...222221...',
    '....2221....', '.....11.....',
)


def draw_pixel_text(text, x, y, color, paint):
    for index, char in enumerate(text):
        left = x + index * 8
        for row, bits in enumerate(GLYPHS[char]):
            bottom = y + (4 - row) * 2
            for col in range(3):
                if bits & (4 >> col):
                    paint((left + col * 2, bottom, left + col * 2 + 2, bottom + 2), color)


def draw_panel(x, icon, palette, opacity):
    y = PANEL_Y
    right = x + PANEL_WIDTH - 1

    def paint(left, bottom, end, top, color):
        rectangle((left, bottom, end, top), faded(color, opacity))

    paint(x + 5, y - 3, right, y - 1, (12, 16, 23, 170))
    paint(x, y + 4, right, y + 43, BORDER)
    paint(x + 4, y, right - 4, y + 47, BORDER)
    paint(x + 3, y + 3, right - 3, y + 44, PANEL)
    paint(x + 4, y + 43, right - 4, y + 44, PANEL_EDGE)
    paint(x + 4, y + 43, x + 38, y + 44, palette[1])
    paint(x + 7, y + 7, x + 38, y + 38, BORDER)
    for row, cells in enumerate(icon):
        bottom = y + 23 + len(icon) - 2 * (row + 1)
        for col, cell in enumerate(cells):
            if cell != '.':
                left = x + 11 + col * 2
                paint(left, bottom, left + 1, bottom + 1, palette[int(cell) - 1])


def faded(color, opacity):
    return (*color[:3], round(color[3] * opacity))


def panel_header(x, name, value, palette, opacity):
    # 5×7 폰트에서 글자 한 칸은 여백 포함 12픽셀이다.
    label(name, x + 45 + len(name) * 6, PANEL_Y + 25, faded(palette[2], opacity))
    label(value, x + PANEL_WIDTH - 8 - len(value) * 6, PANEL_Y + 25, faded(TEXT, opacity))


def draw_meter(x, current, total, palette, opacity, *, percent=False, threshold=None):
    left, right = x + 46, x + PANEL_WIDTH - 10
    y = PANEL_Y + 9
    if percent:
        value = f'{current * 100 // total}%'
        label(value, right + 2 - len(value) * 6, y - 2, faded(TEXT, opacity))
        right -= 54

    rectangle((left - 2, y - 2, right + 2, y + 11), faded(BORDER, opacity))

    def fill(start, end, colors):
        if end < start:
            return
        shadow, color, shine = colors
        rectangle((start, y, end, y + 1), faded(shadow, opacity))
        rectangle((start, y + 2, end, y + 7), faded(color, opacity))
        rectangle((start, y + 8, end, y + 9), faded(shine, opacity))

    width = right - left + 1
    if threshold is not None:
        # 경찰 추격 기준점을 실제 게이지와 같은 비율로 표시한다.
        end = left + int(width * current / total)
        fill(left, end - 1, palette)
        fill(end, right, EMPTY)
        mark = left + int(width * threshold / total)
        rectangle((mark - 1, y - 2, mark, y + 11), faded(BORDER, opacity))
        rectangle((mark - 1, y + 8, mark, y + 11), faded(TEXT, opacity))
        rectangle((mark - 1, y - 2, mark, y + 1), faded(TEXT, opacity))
    else:
        for index in range(total):
            start = left + index * (width + 2) // total
            end = left + (index + 1) * (width + 2) // total - 3
            fill(start, end, palette if index < current else EMPTY)


def draw_stopwatch(elapsed_time, opacity):
    minutes, seconds = divmod(int(elapsed_time), 60)
    text = f'{minutes:02d}:{seconds:02d}'
    cells = list(centered_letters(text, PANEL_Y + 10, 4))
    outline = faded(BORDER, opacity)
    white = faded((255, 255, 255, 255), opacity)
    for x, y, _ in cells:
        rectangle((x - 2, y - 3, x + 6, y + 5), outline)
    for x, y, _ in cells:
        rectangle((x, y, x + 4, y + 3), white)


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
    for reward in deliveries.rewards:
        x, y, elapsed = reward.x, reward.y, reward.elapsed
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
        tags = []
        if reward.fast:
            tags.append('FAST')
        if reward.safe:
            tags.append('SAFE')
        caption = '+'.join(tags) or 'DELIVERY!'
        draw_outlined_text(caption, x - 21, y + 21, MINT[2], alpha, scale=1)
        amount = format_cash(reward.amount, show_plus=True)
        draw_outlined_text(amount, x - (len(amount) * 12 - 3) // 2, y, GOLD[2], alpha)


def format_cash(value, show_plus=False):
    sign = '-' if value < 0 else '+' if show_plus and value > 0 else ''
    return f'{sign}$ {abs(value):,}'


def draw_game_hud(player, deliveries, road_rules, *, elapsed_time=0.0, opacity=1.0):
    step = PANEL_WIDTH + 10
    delivery_x, cash_x = 10, 10 + step
    crime_x, health_x = WIDTH - 2 * step, WIDTH - step

    done, total = deliveries.completed, deliveries.total
    draw_panel(delivery_x, PACKAGE, GOLD, opacity)
    panel_header(delivery_x, 'DELIVERY', f'{done}/{total}', GOLD, opacity)
    draw_meter(delivery_x, done, total, GOLD, opacity, percent=True)

    draw_panel(cash_x, BANKNOTE, MINT, opacity)
    cash_y = PANEL_Y + 16
    if deliveries.fine_time > 0:
        cash_y = PANEL_Y + 25
        fine = 'FINE ' + format_cash(-deliveries.last_fine)
        label(fine, cash_x + 45 + len(fine) * 6, PANEL_Y + 6, faded(RED[2], opacity))
    label('CASH', cash_x + 69, cash_y, faded(MINT[2], opacity))
    balance = deliveries.displayed_cash
    cash = format_cash(balance)
    color = RED[2] if balance < 0 else TEXT
    label(cash, cash_x + PANEL_WIDTH - 8 - len(cash) * 6, cash_y, faded(color, opacity))

    draw_stopwatch(elapsed_time, opacity)

    # 79.9가 80으로 보이지 않도록 표시값과 실제 추격 조건을 일치시킨다.
    crime, limit = road_rules.crime, road_rules.max_crime
    warning = ALERT
    if crime >= PoliceCar.trigger:
        warning = HIT_RED if int(elapsed_time * 4) % 2 == 0 else RED
    draw_panel(crime_x, WARNING, warning, opacity)
    panel_header(crime_x, 'CRIME', f'{int(crime)}/{limit}', warning, opacity)
    draw_meter(crime_x, crime, limit, warning, opacity, threshold=PoliceCar.trigger)

    hit_elapsed = player.collision_duration - player.collision_time
    hit_flash = player.collision_time > 0 and int(hit_elapsed * 8) % 2 == 0
    health = HIT_RED if hit_flash else PINK
    current, maximum = player.durability, player.max_durability
    draw_panel(health_x, HEART, health, opacity)
    panel_header(health_x, 'DURABILITY', f'{current}/{maximum}', health, opacity)
    draw_meter(health_x, current, maximum, health, opacity)


def label(text, x, y, color, pixel=2):
    for left, bottom, _ in centered_letters(text, y, pixel, x):
        rectangle((left, bottom, left + pixel - 1, bottom + pixel - 1), color)


class CrimeFeedback:
    messages = {
        'wrong_way': 'WRONG WAY',
        'red_light': 'RED LIGHT',
        'yellow_light': 'YELLOW LIGHT',
        'wrong_turn': 'WRONG TURN',
        'pedestrian_hit': 'PEDESTRIAN HIT',
    }

    def __init__(self, deliveries):
        self.message = ''
        self.message_time = 0.0
        self.chase_time = 0.0
        self.pursued = False
        # 맨 위 도로의 배달 화살표를 피해서 알림 자리를 한 판 동안 고정한다.
        arrows = [(left + right) // 2 for left, _, right, top in deliveries.remaining
                  if top + 40 >= PANEL_Y - 30]
        step = PANEL_WIDTH + 10
        # 가장 긴 문구 양쪽에 화살표 너비 절반과 4픽셀 여백을 확보한다.
        chase_gap = self.half_width('POLICE CHASE') + 20
        message_gap = self.half_width('YELLOW LIGHT +20') + 20
        self.chase_x = WIDTH - step + PANEL_WIDTH // 2
        self.message_x = self.chase_x - step
        for arrow in sorted(arrows, reverse=True):
            if abs(self.chase_x - arrow) < chase_gap:
                self.chase_x = arrow - chase_gap
            self.message_x = min(self.message_x, self.chase_x - step)
            if abs(self.message_x - arrow) < message_gap:
                self.message_x = arrow - message_gap

    def update(self, rules, pursued, frame_time):
        self.message_time = max(0.0, self.message_time - frame_time)
        self.chase_time = max(0.0, self.chase_time - frame_time)
        # 두 번째 경찰차가 합류해도 추격 시작 알림은 한 번만 띄운다.
        if pursued and not self.pursued:
            self.chase_time = 1.8
        elif not pursued:
            self.chase_time = 0.0
        self.pursued = pursued

        reason = rules.violation
        if reason == 'wrong_way':
            # 역주행 중에는 문구를 유지하되 직전에 뜬 신호 위반이나 충돌을 가리지 않는다.
            if self.message_time == 0 or self.message == self.messages[reason]:
                self.message = self.messages[reason]
                self.message_time = 0.9
        elif reason:
            self.message = self.messages[reason]
            if rules.signal_points:
                self.message += f' +{rules.signal_points}'
            self.message_time = 1.5

    def draw(self):
        if self.message_time > 0:
            self.draw_notice(self.message_x, self.message, self.message_time)
        if self.chase_time > 0:
            self.draw_notice(self.chase_x, 'POLICE CHASE', self.chase_time, chase=True)

    @staticmethod
    def half_width(text):
        return len(text) * 6 + 23

    def draw_notice(self, x, text, remaining, chase=False):
        opacity = min(1.0, remaining / 0.3)
        y = PANEL_Y - 25 + round(4 * (1 - opacity))
        half = self.half_width(text)
        red, blue = (255, 76, 83, 255), (68, 175, 255, 255)
        left, right = red, blue if chase else red
        if chase and int(remaining * 6) % 2:
            left, right = right, left
        rectangle((x - half, y - 5, x + half - 1, y + 18), faded(BORDER, opacity))
        rectangle((x - half, y - 3, x - half + 3, y + 16), faded(left, opacity))
        rectangle((x + half - 4, y - 3, x + half - 1, y + 16), faded(right, opacity))
        if chase:
            label(text, x, y, faded(TEXT, opacity))
        else:
            label('!', x - half + 13, y, faded(red, opacity))
            label(text, x + 6, y, faded(ALERT[2], opacity))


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
    bottom, top = y - 260, y + 260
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

    rectangle((left + 18, top - 194, right - 18, top - 114), BORDER)
    rectangle((x, top - 182, x + 1, top - 126), PANEL_EDGE)
    label('TIME', x - 119, top - 140, TEXT)
    label(format_time(time_cs), x - 119, top - 181, TEXT, 4)
    record_label = 'NEW BEST' if new_best else 'BEST'
    if not best.saved:
        record_label = 'BEST / NOT SAVED'
    label(record_label, x + 119, top - 140, GOLD[2])
    label(format_time(best.value), x + 119, top - 181, GOLD[2], 4)

    label(f'DELIVERIES {deliveries.completed}/{deliveries.total}', x - 119, top - 222, GOLD[2])
    label(f'TOTAL HITS {crashes}', x + 119, top - 222, PINK[2])
    rectangle((left + 18, top - 236, right - 18, top - 235), PANEL_EDGE)

    muted = (156, 173, 190, 255)
    for i, (name, count, rate) in enumerate(deliveries.breakdown):
        row_y = top - 263 - i * 27
        color = MINT[2] if rate > 0 else RED[2]
        amount = format_cash(count * rate, show_plus=True)
        label(name, left + 32 + len(name) * 6, row_y, TEXT if count else muted)
        label(f'{count:>2} X {format_cash(abs(rate)):<7}', x, row_y, muted)
        label(amount, right - 32 - len(amount) * 6, row_y, color if count else muted)

    rectangle((left + 18, bottom + 58, right - 18, bottom + 109), BORDER)
    cash = format_cash(deliveries.earned)
    label('NET PAY', left + 95, bottom + 73, TEXT, 3)
    label(cash, right - 32 - len(cash) * 9, bottom + 73,
          MINT[2] if deliveries.earned >= 0 else RED[2], 3)
    keycap('R', x - 135, bottom + 24, MINT[2])
    label('RESTART', x - 65, bottom + 25, TEXT)
    keycap('ESC', x + 55, bottom + 24, TEXT)
    label('EXIT', x + 123, bottom + 25, TEXT)
