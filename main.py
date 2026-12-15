from functools import partial
import gc

from pico2d import (open_canvas, close_canvas, clear_canvas, update_canvas,
                    get_events, get_time, delay)
from sdl2 import (KMOD_ALT, SDL_QUIT, SDL_KEYDOWN, SDL_KEYUP, SDLK_ESCAPE,
                  SDLK_F11, SDLK_RETURN, SDLK_r, SDLK_SPACE,
                  SDL_GetModState, SDL_GetWindowFlags,
                  SDL_SetRenderDrawBlendMode, SDL_BLENDMODE_BLEND,
                  SDL_SetWindowFullscreen, SDL_SetWindowTitle, SDL_WINDOW_FULLSCREEN_DESKTOP,
                  SDL_RenderSetLogicalSize, SDL_GetError, SDL_CreateTexture,
                  SDL_PIXELFORMAT_RGBA8888, SDL_TEXTUREACCESS_TARGET,
                  SDL_GetRenderTarget, SDL_SetRenderTarget)
import pico2d.pico2d as pico
import game_world
from game_audio import GameAudio
from city import (City, Building, WIDTH, HEIGHT, STREET_HEIGHT, STREET_LANE_OFFSET,
                  BUILDING_FRONT_OFFSET, BLOCK_HEIGHT, BLOCK_STEP, LONG_BLOCK_SPANS)
from player import Player
from hud import (CrimeFeedback, draw_game_hud, draw_game_result, draw_damage_number,
                 draw_delivery_rewards, draw_controls)
from records import BestTime
from road_rules import RoadRules
from delivery import Deliveries, DELIVERY_COUNT
from ride_guide import RideGuide
from pedestrian import Pedestrian, build_sidewalks
from pedestrian_art import OUTFITS
from traffic import Car, TurningCar, POLICE
from police import PoliceCar, PursuitRoads
from title_screen import TITLE, draw_title_screen
from opening_ride import OpeningRide
import random


def draw_city_scene(pedestrians, player=None, deliveries=None, marker_opacity=1.0):
    clear_canvas()
    # 배달 영역은 노면에, 화살표와 보상은 차량 위에 그린다.
    zones = None
    if deliveries is not None and marker_opacity > 0:
        zones = partial(deliveries.draw_zones, opacity=marker_opacity)
    game_world.render(foreground=player, after_background=zones)
    for pedestrian in pedestrians:
        pedestrian.draw(in_front=True)
    if deliveries is not None:
        if marker_opacity > 0:
            deliveries.draw_arrows(opacity=marker_opacity)
        player.draw_player_marker()
        draw_delivery_rewards(deliveries)
    if player and player.collision_time > 0:
        draw_damage_number(player)


def draw_play_scene(pedestrians, player, deliveries, shake_frame):
    dx, dy = player.shake_offset()
    if not shake_frame or (dx == 0 and dy == 0):
        draw_city_scene(pedestrians, player, deliveries)
        return

    # 충돌 순간만 월드를 별도 화면에 그린다. 조금 확대해 흔들릴 때 빈 가장자리를 가린다.
    previous = SDL_GetRenderTarget(pico.renderer)
    if SDL_SetRenderTarget(pico.renderer, shake_frame.texture) != 0:
        draw_city_scene(pedestrians, player, deliveries)
        return
    try:
        draw_city_scene(pedestrians, player, deliveries)
    finally:
        SDL_SetRenderTarget(pico.renderer, previous)
    shake_frame.draw(WIDTH // 2 + dx, HEIGHT // 2 + dy, WIDTH + 8, HEIGHT + 4)


def toggle_fullscreen(city=None):
    is_full = bool(SDL_GetWindowFlags(pico.window) & SDL_WINDOW_FULLSCREEN_DESKTOP)
    flag = 0 if is_full else SDL_WINDOW_FULLSCREEN_DESKTOP
    if SDL_SetWindowFullscreen(pico.window, flag) == 0:
        SDL_RenderSetLogicalSize(pico.renderer, WIDTH, HEIGHT)
        if city is not None:
            city.refresh_ground()


def handle_window_shortcut(event, city=None):
    if event.type != SDL_KEYDOWN:
        return False
    if event.key == SDLK_F11 or (event.key == SDLK_RETURN and (SDL_GetModState() & KMOD_ALT)):
        toggle_fullscreen(city)
        return True
    return False


def release_caches():
    City.cached_images.clear()
    Building.images.clear()
    Car.images.clear()
    Pedestrian.images.clear()
    Player.cached_images.clear()


def show_title_screen(city, pedestrians, player):
    preview_objects = (city, *city.cars, *pedestrians)
    guide = None
    previous_time = get_time()
    while True:
        current_time = get_time()
        frame_time = min(current_time - previous_time, 0.05)
        previous_time = current_time

        for obj in preview_objects:
            obj.update(frame_time)
        draw_city_scene(pedestrians)
        if guide is None:
            draw_title_screen()
        else:
            guide.draw(player)
        update_canvas()

        # 안내문이 화면에 한 번은 그려진 뒤에만 출발 입력을 받는다.
        guide_shown = guide is not None
        for event in get_events():
            if event.type == SDL_QUIT or (event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE):
                return False
            if handle_window_shortcut(event, city):
                continue
            if event.type == SDL_KEYDOWN:
                if guide is None:
                    guide = RideGuide(DELIVERY_COUNT)
                elif guide_shown and event.key == SDLK_SPACE:
                    return True
        delay(0.001)


def fade_in(elapsed, start, duration):
    progress = max(0.0, min(1.0, (elapsed - start) / duration))
    return progress * progress * (3.0 - 2.0 * progress)


def play_opening_ride(ride, pedestrians, deliveries, road_rules, audio):
    city, player = ride.city, ride.rider
    background_objects = (*city.cars, *pedestrians)
    audio.start_ride()
    previous_time = get_time()
    elapsed = 0.0
    while True:
        for event in get_events():
            if event.type == SDL_QUIT or (event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE):
                return False
            if handle_window_shortcut(event, city):
                continue
            if event.type in (SDL_KEYDOWN, SDL_KEYUP):
                player.handle_event(event)

        current_time = get_time()
        frame_time = min(current_time - previous_time, 0.05)
        previous_time = current_time
        elapsed += frame_time
        arrived = ride.update(frame_time, pedestrians)
        if not arrived:
            for obj in background_objects:
                obj.update(frame_time)
        marker_opacity = fade_in(elapsed, 0.26, 1.0)
        hud_opacity = fade_in(elapsed, 0.12, 1.0)
        draw_city_scene(pedestrians, player, deliveries, marker_opacity)
        if hud_opacity > 0:
            draw_game_hud(player, deliveries, road_rules, opacity=hud_opacity)
            draw_controls(deliveries.total, hud_opacity)
        update_canvas()
        if arrived:
            city.resume_street_signals()
            return True
        delay(0.001)


def main():
    open_canvas(WIDTH, HEIGHT, sync=True)
    pico.hide_lattice()
    pico.print_fps = lambda: None
    SDL_SetWindowTitle(pico.window, TITLE.encode('utf-8'))
    # 바탕화면 해상도는 유지하고 게임 좌표를 전체 화면에 맞춘다.
    if SDL_SetWindowFullscreen(pico.window, SDL_WINDOW_FULLSCREEN_DESKTOP) != 0:
        print('전체화면 전환 실패:', SDL_GetError().decode('utf-8', errors='replace'))
    if SDL_RenderSetLogicalSize(pico.renderer, WIDTH, HEIGHT) != 0:
        print('화면 크기 설정 실패:', SDL_GetError().decode('utf-8', errors='replace'))
    # 도형의 알파값을 적용해 건물을 반투명하게 그린다.
    SDL_SetRenderDrawBlendMode(pico.renderer, SDL_BLENDMODE_BLEND)
    best = BestTime()
    audio = GameAudio()
    texture = SDL_CreateTexture(pico.renderer, SDL_PIXELFORMAT_RGBA8888,
                                SDL_TEXTUREACCESS_TARGET, WIDTH, HEIGHT)
    shake_frame = pico.Image(texture) if texture else None
    city = None
    first_round = True
    try:
        while True:
            city = City()
            try:
                restart = play_round(city, best, first_round, audio, shake_frame)
            finally:
                game_world.clear()
                city.cars.clear()
            if not restart:
                break
            first_round = False
    finally:
        shake_frame = None
        city = None
        release_caches()
        audio.close()
        gc.collect()
        close_canvas()


def play_round(city, best, first_round, audio, shake_frame=None):
    # 캔버스와 최고 기록을 유지하고, 판마다 새 월드와 캐릭터를 만든다.
    cars = city.cars
    pursuit_roads = PursuitRoads(city)
    avenue_lanes = (145, 185, 620, 660, 1095, 1135)
    avenue_models = (POLICE, 1, 2, POLICE, 1, 0)
    lane_offset = STREET_LANE_OFFSET
    for x, model in zip(avenue_lanes, avenue_models):
        direction = 1 if x in (185, 660, 1135) else -1
        if x == 185:
            road = city.street_bottoms[1]
            cars.append(TurningCar(x, direction, road - 65, horizontal=False,
                                   model=model, city=city, turn='right', junction=1,
                                   exit_lane=road + lane_offset))
        elif x == 620:
            road = city.street_bottoms[2]
            cars.append(TurningCar(x, direction, road + STREET_HEIGHT + 65, horizontal=False,
                                   model=model, city=city, turn='left', junction=2,
                                   exit_lane=road + lane_offset))
        elif model == POLICE:
            cars.append(PoliceCar(x, direction, random.randint(300, HEIGHT - 30),
                                  pursuit_roads, city=city))
        else:
            cars.append(Car(x, direction, random.randint(300, HEIGHT - 30),
                            model=model, city=city))

    street_lanes = ((lane_offset, 1), (STREET_HEIGHT - lane_offset, -1))
    street_models = ((0, 2), (1, POLICE), (2, 0), (0, 1))
    for row, (road_bottom, models) in enumerate(zip(city.street_bottoms, street_models)):
        for (offset, direction), model in zip(street_lanes, models):
            y = road_bottom + offset
            if row == 2 and direction == 1:
                cars.append(TurningCar(990, direction, y, horizontal=True, model=model,
                                       city=city, turn='left', junction=2, exit_lane=1135))
            elif row == 3 and direction == -1:
                cars.append(TurningCar(765, direction, y, horizontal=True, model=model,
                                       city=city, turn='right', junction=1, exit_lane=660))
            elif model == POLICE:
                cars.append(PoliceCar(random.randint(350, WIDTH - 30), direction, y,
                                      pursuit_roads, horizontal=True, city=city))
            else:
                cars.append(Car(random.randint(350, WIDTH - 30), direction,
                                y, horizontal=True, model=model, city=city))
    # 각 기존 차선에 후속 차량을 한 대씩 배치한다.
    for index, lead in enumerate(cars[:]):
        if lead.horizontal:
            x = max((398, 875), key=lambda candidate: abs(candidate - lead.x))
            y = lead.y
        else:
            x = lead.x
            y = max((344, 664), key=lambda candidate: abs(candidate - lead.y))
        cars.append(Car(x, lead.direction, y, horizontal=lead.horizontal,
                        model=(index + 1) % POLICE, city=city))

    player = Player(city.obstacles, city.blocks, cars, audio=audio)
    player.visible = False
    police = [car for car in cars if isinstance(car, PoliceCar)]
    game_world.add_object(city, 0)
    game_world.add_object(player, 1)
    for car in cars:
        game_world.add_object(car, 1)
    sidewalks = build_sidewalks(city)
    pedestrians = []
    for model, start in enumerate(random.sample(list(sidewalks), len(OUTFITS))):
        pedestrian = Pedestrian(city, sidewalks, start, model)
        pedestrians.append(pedestrian)
        game_world.add_object(pedestrian, 1)

    # 위에서 아래 순서. 각 행을 따라 상점가와 주거가의 건물 조합을 바꾼다.
    streets = (
        (('diner', 'green_store', 'brick', 'apartment', 'cafe'),
         ('warehouse', 'store', 'brownstone', 'cafe', 'tall_brick')),
        (('apartment', 'brownstone', 'store', 'tall_brick', 'brick'),
         ('cafe', 'green_store', 'warehouse', 'apartment', 'diner')),
        (('diner', 'warehouse', 'brick', 'green_store', 'brownstone'),
         ('tall_brick', 'store', 'apartment', 'brick', 'cafe')),
        (('green_store', 'cafe', 'tall_brick', 'store', 'warehouse'),
         ('tall_brick', 'green_store', 'brownstone', 'warehouse', 'diner')),
        (('diner', 'brick', 'apartment', 'brownstone', 'green_store'),
         ('brownstone', 'apartment', 'store', 'cafe', 'brick')),
    )
    # 각 건물의 기본 폭과 화면 높이. 낮은 상가 뒤로는 도로가 보인다.
    dimensions = {
        'brick': (70, 79), 'apartment': (96, 88), 'store': (98, 61),
        'cafe': (76, 78), 'tall_brick': (76, 94), 'green_store': (98, 65),
        'brownstone': (55, 85), 'warehouse': (68, 92), 'diner': (110, 59),
    }
    edge_buildings = ('tall_brick', 'warehouse', 'brownstone', 'apartment')
    gap = 1
    block_inset = 15
    for block_index, (left, bottom, right, top) in enumerate(city.blocks):
        start = left + block_inset
        end = right - block_inset
        building_bottom = bottom + BUILDING_FRONT_OFFSET
        is_short_block = right - left <= 200
        if is_short_block:
            # 좁은 블록은 안쪽 경계를 기준으로 두 채를 두며 바깥쪽 건물은 화면에서 잘린다.
            edge_index = (block_index // 4 + (2 if left else 0)) % len(edge_buildings)
            inner = edge_buildings[edge_index]
            outer = edge_buildings[(edge_index + 1) % len(edge_buildings)]
            row_width = dimensions[inner][0] + dimensions[outer][0] + gap
            if left == 0:
                start = end - row_width
                kinds = (outer, inner)
            else:
                end = start + row_width
                kinds = (inner, outer)
            selected = [(kind, *dimensions[kind]) for kind in kinds]
        else:
            row = (HEIGHT - top) // BLOCK_STEP
            column = LONG_BLOCK_SPANS.index((left, right))
            width_factors = (0.92, 1.06, 0.97, 1.08, 0.95)
            selected = []
            for i, kind in enumerate(streets[row][column]):
                width, height = dimensions[kind]
                factor = width_factors[(block_index + i * 2) % len(width_factors)]
                selected.append((kind, round(width * factor), height))

        # 간격을 먼저 빼고 남은 폭을 각 건물의 폭에 비례해 나눈다.
        total_width = sum(width for _, width, _ in selected)
        gap_count = len(selected) - 1
        available_width = end - start - gap * gap_count
        width_scale = available_width / total_width
        used_width = 0
        placements = []
        for index, (kind, width, height) in enumerate(selected):
            x = start + index * gap + round(used_width * width_scale)
            used_width += width
            right_edge = start + index * gap + round(used_width * width_scale)
            # 낮은 지붕 위로 주차 차량의 바퀴와 공사 표지가 잘리지 않도록 한다.
            for x1, y1, x2, _ in city.obstacle_draw_boxes:
                if x1 < right_edge and x2 > x and top - 4 <= y1 <= top + 3:
                    height = min(height, y1 - building_bottom - 1)
            box = (x, building_bottom, right_edge, building_bottom + height)
            placements.append((kind, box))

        block_area = (left, building_bottom, right, max(box[3] for _, box in placements))
        for kind, box in placements:
            game_world.add_object(Building(box, player, block_area, kind), 2)

    if first_round and not show_title_screen(city, pedestrians, player):
        return False

    buildings = game_world.world[2]
    departure_base = HEIGHT - 3 * BLOCK_STEP - BLOCK_HEIGHT + BUILDING_FRONT_OFFSET
    departure_diner = next(building for building in buildings
                           if building.kind == 'diner' and building.box[1] == departure_base
                           and building.block_area[0] == LONG_BLOCK_SPANS[-1][0])
    ride = OpeningRide(city, player, departure_diner)
    deliveries = Deliveries(city, buildings, player.size,
                            start_bounds=player.bounds(*ride.departure), audio=audio)
    road_rules = RoadRules(city)
    crime_feedback = CrimeFeedback(deliveries)
    if not play_opening_ride(ride, pedestrians, deliveries, road_rules, audio):
        return False

    if shake_frame is None:
        texture = SDL_CreateTexture(pico.renderer, SDL_PIXELFORMAT_RGBA8888,
                                    SDL_TEXTUREACCESS_TARGET, WIDTH, HEIGHT)
        shake_frame = pico.Image(texture) if texture else None
    result = None
    show_result = False
    new_best = False
    time_cs = 0
    elapsed_time = 0.0
    started_at = previous_time = get_time()
    while True:
        for event in get_events():
            if event.type == SDL_QUIT or (event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE):
                return False
            if handle_window_shortcut(event, city):
                continue
            if show_result and event.type == SDL_KEYDOWN and event.key == SDLK_r:
                return True
            if result is None and event.type in (SDL_KEYDOWN, SDL_KEYUP):
                player.handle_event(event)
        current_time = get_time()
        frame_time = min(current_time - previous_time, 0.05)
        previous_time = current_time
        if result is None:
            elapsed_time = current_time - started_at
            previous_position = player.x, player.y
            durability_before = player.durability
            game_world.update(frame_time)
            road_rules.update(player, previous_position, pedestrians, frame_time)
            deliveries.apply_penalties(road_rules, player.durability < durability_before)
            if player.durability == 0:
                deliveries.rewards.clear()
                deliveries.fine_time = 0.0
                result = False
            else:
                for car in police:
                    car.respond(player, road_rules.crime)
                pursued = any(car.pursuing for car in police)
                # 같은 순간에 위반과 추격이 발생하면 사이렌만 한 번 울린다.
                if pursued and not crime_feedback.pursued:
                    audio.play('police_alert')
                elif road_rules.violation in ('red_light', 'yellow_light', 'wrong_turn'):
                    audio.play('traffic_alert')
                crime_feedback.update(road_rules, pursued, frame_time)
                deliveries.update(player.bounds(), frame_time, elapsed_time)
                if not deliveries.remaining:
                    result = True

            if result is not None:
                time_cs = round(elapsed_time * 100)
                if result:
                    new_best = best.submit(time_cs)
        else:
            # 도착 기록과 게임을 멈춘 상태에서 마지막 연출만 끝까지 재생한다.
            deliveries.advance_rewards(frame_time)
            if player.collision_time > 0:
                player.advance_impact(frame_time)

        if not show_result and (result is False or (result is True and not deliveries.rewards)):
            show_result = True
            audio.show_result(result)
        draw_play_scene(pedestrians, player, None if show_result else deliveries, shake_frame)
        draw_game_hud(player, deliveries, road_rules, elapsed_time=elapsed_time)
        if result is None:
            crime_feedback.draw()
        if show_result:
            crashes = player.max_durability - player.durability
            draw_game_result(deliveries, result, time_cs, crashes, best, new_best)
        elif result is None and elapsed_time < 2.0:
            draw_controls(deliveries.total, 1.0 - fade_in(elapsed_time, 1.5, 0.5))
        update_canvas()
        delay(0.001)


if __name__ == '__main__':
    main()
