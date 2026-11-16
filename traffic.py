import random
from pico2d import load_image
from city import WIDTH, HEIGHT, ASSETS


class Car:
    image = None

    def __init__(self, x, direction, y, horizontal=False):
        self.x = x
        self.y = y
        self.direction = direction
        self.horizontal = horizontal
        self.speed = random.randint(65, 120)
        self.width = 42
        self.height = 26
        if Car.image is None:
            Car.image = load_image(str(ASSETS / 'car_side.png'))

    def bounds(self):
        return (self.x - self.width / 2, self.y - self.height / 2,
                self.x + self.width / 2, self.y + self.height / 2)

    def update(self, frame_time):
        if self.horizontal:
            self.x += self.direction * self.speed * frame_time
            if self.direction > 0 and self.x > WIDTH + self.width:
                self.x = -self.width
            elif self.direction < 0 and self.x < -self.width:
                self.x = WIDTH + self.width
        else:
            self.y += self.direction * self.speed * frame_time
            if self.direction > 0 and self.y > HEIGHT + self.height:
                self.y = -self.height
            elif self.direction < 0 and self.y < -self.height:
                self.y = HEIGHT + self.height

    def draw(self):
        # 세로로 이동할 때도 옆모습을 유지한다.
        flip = 'h' if self.horizontal and self.direction < 0 else ''
        self.image.composite_draw(0, flip, self.x, self.y, self.width, self.height)
