from math import hypot

from city import AVENUE_LEFTS, AVENUE_WIDTH, STREET_HEIGHT, overlaps


class OpeningRide:
    avenue_green = ('green', 'red', None, 0)
    left_green = ('red', 'red', (False, 'left'), 0)
    street_green = ('red', 'green', None, 0)

    def __init__(self, city, rider, diner):
        self.city = city
        self.rider = rider
        self.segment = 0
        street = city.street_bottoms[0]
        diner_x = round((diner.box[0] + diner.box[2]) / 2)
        entry_x = AVENUE_LEFTS[-1] + AVENUE_WIDTH - 25
        westbound_y = street + STREET_HEIGHT - 20
        # 우측 대로를 올라와 좌회전한 뒤, 공사 구간을 비켜 식당 앞 도로변에 선다.
        self.route = (
            (entry_x, street + 20, self.avenue_green),
            (entry_x - 27, westbound_y - 3, self.left_green),
            (entry_x - 53, westbound_y, self.left_green),
            (diner_x + 100, westbound_y, self.street_green),
            (diner_x + 79, street + 38, self.street_green),
            (diner_x + 33, street + 38, self.street_green),
            (diner_x, street + 11, self.street_green),
        )
        rider.x, rider.y = entry_x, -32
        rider.face_motion(0, 1)
        rider.visible = True
        city.opening_rider = rider
        city.opening_signal = self.avenue_green
        # 식당 앞쪽 차로로 들어오는 차량은 인트로가 끝날 때까지 앞에서 기다린다.
        city.opening_stop_x = diner_x - 53

    def turn_space_clear(self):
        entry_x, entry_y, _ = self.route[0]
        exit_x, _, _ = self.route[2]
        stop_line = self.city.stop_lines(False, -1)[0]
        half = self.rider.size / 2
        turn_box = (exit_x - half, entry_y - half, entry_x - half, stop_line)
        return not any(not car.horizontal and car.direction < 0
                       and overlaps(turn_box, car.bounds()) for car in self.city.cars)

    def update(self, frame_time, pedestrians):
        rider = self.rider
        if self.segment == 1 and rider.x == self.route[0][0] and not self.turn_space_clear():
            rider.animate('idle', frame_time)
            return False
        target_x, target_y, _ = self.route[self.segment]
        dx, dy = target_x - rider.x, target_y - rider.y
        distance = hypot(dx, dy)
        final = self.segment == len(self.route) - 1
        speed = max(75, min(235, 6 * distance)) if final else 235
        step = min(distance, speed * frame_time)
        direction_x, direction_y = dx / distance, dy / distance
        x = rider.x + direction_x * step
        y = rider.y + direction_y * step
        bounds = rider.bounds(x, y)
        if any(overlaps(bounds, other.bounds()) for other in (*self.city.cars, *pedestrians)):
            rider.animate('idle', frame_time)
            return False

        rider.x, rider.y = x, y
        rider.face_motion(direction_x, direction_y)
        rider.animate('drive', frame_time)
        if step < distance:
            return False

        rider.x, rider.y = target_x, target_y
        if final:
            rider.animate('idle', 0)
            return True
        self.segment += 1
        self.city.opening_signal = self.route[self.segment][2]
        return False
