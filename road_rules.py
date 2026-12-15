from city import AVENUE_LEFTS, AVENUE_WIDTH, CROSSWALK_OFFSET, STREET_HEIGHT, overlaps


class RoadRules:
    max_crime = 100
    wrong_way_rate = 12
    wrong_way_grace = 0.35
    signal_penalty = 20
    decay_delay = 3
    decay_rate = 6

    def __init__(self, city):
        self.city = city
        self.crime = 0.0
        self.quiet_time = 0.0
        self.wrong_way_time = 0.0
        self.pedestrian_contacts = set()
        self.passive_pedestrians = set()
        self.pending_turn = None
        self.violation = None
        self.signal_violation = False
        self.signal_points = 0

    def is_wrong_way(self, x, y, dx, dy):
        street = next((b for b in self.city.street_bottoms if b <= y <= b + STREET_HEIGHT), None)
        avenue = next((l for l in AVENUE_LEFTS if l <= x <= l + AVENUE_WIDTH), None)
        # 교차로와 중앙선 근처에서 방향을 바꾸는 동작은 제외한다.
        if street is not None and avenue is None and abs(dx) > abs(dy):
            lane = y - (street + STREET_HEIGHT / 2)
            return abs(lane) > 4 and lane * dx > 0
        if avenue is not None and street is None and abs(dy) > abs(dx):
            lane = x - (avenue + AVENUE_WIDTH / 2)
            return abs(lane) > 4 and lane * dy < 0
        return False

    def crossed_signal(self, previous, current):
        old_x, old_y = previous
        x, y = current
        for horizontal, start, end in ((True, old_x, x), (False, old_y, y)):
            light = self.city.signal_color(horizontal)
            if start == end or light == 'green':
                continue
            direction = 1 if end > start else -1
            for index, line in enumerate(self.city.stop_lines(horizontal, direction)):
                if not start * direction <= line * direction < end * direction:
                    continue
                fraction = (line - start) / (end - start)
                if horizontal:
                    cross = old_y + (y - old_y) * fraction
                    bottom = next((b for b in self.city.street_bottoms
                                   if b <= cross <= b + STREET_HEIGHT), None)
                    if bottom is None:
                        continue
                    left = AVENUE_LEFTS[index]
                else:
                    cross = old_x + (x - old_x) * fraction
                    left = next((l for l in AVENUE_LEFTS if l <= cross <= l + AVENUE_WIDTH), None)
                    if left is None:
                        continue
                    bottom = self.city.street_bottoms[index]

                for turn in ('left', 'right'):
                    if self.city.turn_allowed(horizontal, turn):
                        # 화살표 신호로 들어갔다면 실제로 어느 방향으로 나가는지 확인한다.
                        sign = 1 if turn == 'left' else -1
                        exit_direction = direction * sign * (1 if horizontal else -1)
                        pad = CROSSWALK_OFFSET + 3
                        region = (left - pad, bottom - pad, left + AVENUE_WIDTH + pad,
                                  bottom + STREET_HEIGHT + pad)
                        self.pending_turn = region, horizontal, exit_direction
                        return False
                self.violation = 'red_light' if light == 'red' else 'yellow_light'
                return True
        return False

    def wrong_turn_exit(self, x, y):
        if self.pending_turn is None:
            return False
        (left, bottom, right, top), horizontal, expected = self.pending_turn
        if left <= x <= right and bottom <= y <= top:
            return False
        self.pending_turn = None
        if horizontal:
            return not (y > top if expected > 0 else y < bottom)
        return not (x > right if expected > 0 else x < left)

    def update(self, rider, previous, pedestrians, frame_time):
        x, y = rider.x, rider.y
        dx, dy = x - previous[0], y - previous[1]
        moved = dx != 0 or dy != 0
        added = 0.0
        # 이번 프레임의 판정만 전달한다. 동시에 일어나면 보행자, 신호, 역주행 순이다.
        self.violation = None
        self.signal_violation = False
        self.signal_points = 0

        wrong_way = self.is_wrong_way(x, y, dx, dy)
        if wrong_way:
            before = self.wrong_way_time
            self.wrong_way_time += frame_time
            counted = (max(0, self.wrong_way_time - self.wrong_way_grace)
                       - max(0, before - self.wrong_way_grace))
            added += counted * self.wrong_way_rate
            if counted > 0:
                self.violation = 'wrong_way'
        else:
            self.wrong_way_time = 0.0

        if moved:
            bad_turn = self.wrong_turn_exit(x, y)
            if bad_turn or self.crossed_signal(previous, (x, y)):
                # 범죄 수치가 이미 최대이거나 보행자 충돌이 겹쳐도 위반은 한 번 기록한다.
                self.signal_violation = True
                if bad_turn:
                    self.violation = 'wrong_turn'
                # 상한 근처에서는 실제 표시 수치가 오른 만큼만 알린다.
                room = max(0, self.max_crime - int(self.crime + added))
                self.signal_points = min(self.signal_penalty, room)
                added += self.signal_penalty

        bounds = rider.bounds()
        contacts = {person for person in pedestrians if overlaps(bounds, person.bounds())}
        self.pedestrian_contacts &= contacts
        self.passive_pedestrians &= contacts
        if not moved or rider.invulnerability_time > 0:
            # 정차 중이거나 무적 중에 겹친 보행자는 이후 보행자 쪽으로 전진할 때만 충돌 처리한다.
            self.passive_pedestrians |= contacts - self.pedestrian_contacts
        else:
            unpenalized = contacts - self.pedestrian_contacts
            struck = [
                person for person in unpenalized
                if person not in self.passive_pedestrians
                or (person.x == previous[0] and person.y == previous[1])
                or (person.x - previous[0]) * dx + (person.y - previous[1]) * dy > 0
            ]
            if struck:
                nearest = min(struck, key=lambda p: (p.x - x) ** 2 + (p.y - y) ** 2)
                self.pedestrian_contacts.update(struck)
                self.passive_pedestrians.difference_update(struck)
                self.violation = 'pedestrian_hit'
                self.signal_points = 0
                added = self.max_crime
                rider.take_hit(nearest.bounds())

        if added > 0:
            self.crime = min(self.max_crime, self.crime + added)
            self.quiet_time = 0.0
        else:
            before = self.quiet_time
            self.quiet_time += frame_time
            elapsed = (max(0, self.quiet_time - self.decay_delay)
                       - max(0, before - self.decay_delay))
            self.crime = max(0.0, self.crime - elapsed * self.decay_rate)
