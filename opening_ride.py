from math import hypot

from city import (AVENUE_LEFTS, AVENUE_WIDTH, BUILDING_FRONT_OFFSET, STREET_HEIGHT,
                  STREET_CAR_HEIGHT, STREET_LANE_OFFSET, overlaps)


class OpeningRide:
    avenue_green = ('green', 'red', None, 0)
    left_green = ('red', 'red', (False, 'left'), 0)
    street_green = ('red', 'green', None, 0)

    def __init__(self, city, rider, diner):
        self.city = city
        self.rider = rider
        self.segment = 0
        curb_y = diner.box[1] - BUILDING_FRONT_OFFSET
        street = curb_y - STREET_HEIGHT
        diner_x = round((diner.box[0] + diner.box[2]) / 2)
        self.departure = (diner_x, curb_y - rider.size / 2 - 1)
        entry_x = AVENUE_LEFTS[-1] + AVENUE_WIDTH - 25
        westbound_y = street + STREET_HEIGHT - 20
        # 먼저 들어온 오른쪽 진행 차량을 완전히 지난 뒤 좌회전한다.
        turn_y = street + STREET_LANE_OFFSET + (STREET_CAR_HEIGHT + rider.size) / 2 + 1
        # 우측 대로에서 좌회전한 뒤 식당 입구 앞 도로변으로 붙는다.
        self.route = (
            (entry_x, turn_y, self.avenue_green),
            (entry_x - 27, westbound_y - 3, self.left_green),
            (entry_x - 53, westbound_y, self.left_green),
            (*self.departure, self.street_green),
        )
        rider.x, rider.y = entry_x, -32
        rider.face_motion(0, 1)
        rider.visible = True
        city.opening_rider = rider
        city.opening_signal = self.avenue_green
        # 식당 앞쪽 차로로 들어오는 차량은 인트로가 끝날 때까지 앞에서 기다린다.
        city.opening_stop_x = city.stop_lines(True, -1)[-1]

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
