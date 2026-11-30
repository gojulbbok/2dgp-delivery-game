from pico2d import (open_canvas, close_canvas, clear_canvas, update_canvas,
                    get_events, get_time, delay, load_font)
from sdl2 import (SDL_QUIT, SDL_KEYDOWN, SDL_KEYUP, SDLK_ESCAPE,
                  SDL_SetRenderDrawBlendMode, SDL_BLENDMODE_BLEND,
                  SDL_SetWindowFullscreen, SDL_WINDOW_FULLSCREEN_DESKTOP,
                  SDL_RenderSetLogicalSize, SDL_GetError)
import pico2d.pico2d as pico
import game_world
from city import City, Building, WIDTH, HEIGHT, STREET_HEIGHT, STREET_LANE_OFFSET, ROADSIDE_GAP, BUILDING_FRONT_OFFSET, BLOCK_STEP, LONG_BLOCK_SPANS
from player import Player
from hud import draw_game_hud
from road_rules import RoadRules
from delivery import Deliveries
from pedestrian import Pedestrian, build_sidewalks
from pedestrian_art import OUTFITS
from traffic import Car, TurningCar, POLICE
from police import PoliceCar, PursuitRoads
import random


def main():
    open_canvas(WIDTH, HEIGHT, sync=True)
    # 바탕화면 해상도는 유지하고 게임 좌표를 전체 화면에 맞춘다.
    if SDL_SetWindowFullscreen(pico.window, SDL_WINDOW_FULLSCREEN_DESKTOP) != 0:
        print('전체화면 전환 실패:', SDL_GetError().decode('utf-8', errors='replace'))
    if SDL_RenderSetLogicalSize(pico.renderer, WIDTH, HEIGHT) != 0:
        print('화면 크기 설정 실패:', SDL_GetError().decode('utf-8', errors='replace'))
    # 도형의 알파값을 적용해 건물을 반투명하게 그린다.
    SDL_SetRenderDrawBlendMode(pico.renderer, SDL_BLENDMODE_BLEND)
    city = City()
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

    player = Player(city.obstacles, city.blocks, cars)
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

    # 건물 폭을 기준으로 배치하고 건물 사이 간격을 일정하게 유지한다.
    building_types = (('brick', 70, 129), ('apartment', 96, 145),
                      ('store', 98, 125), ('cafe', 76, 135),
                      ('tall_brick', 76, 150), ('green_store', 98, 137),
                      ('brownstone', 55, 145), ('warehouse', 68, 150))
    diner = ('diner', 110, 81)
    edge_buildings = (('tall_brick', 76, 150), ('warehouse', 68, 150),
                      ('brownstone', 55, 145), ('apartment', 76, 145))
    for block_index, (left, bottom, right, top) in enumerate(city.blocks):
        gap = 2
        building_bottom = bottom + BUILDING_FRONT_OFFSET
        height_scale = 0.72
        if right - left <= 200:
            # 좁은 블록의 안쪽 경계를 기준으로 두 채를 붙인다. 바깥채는 화면에서 잘린다.
            edge_index = (block_index // 4 + (2 if left else 0)) % len(edge_buildings)
            inner = edge_buildings[edge_index]
            outer = edge_buildings[(edge_index + 1) % len(edge_buildings)]
            row_width = inner[1] + outer[1] + gap
            if left == 0:
                end = right - 15
                groups = [(end - row_width, end, (outer, inner))]
            else:
                start = left + 15
                groups = [(start, start + row_width, (inner, outer))]
        else:
            selected = [building_types[(block_index * 2 + i) % len(building_types)]
                        for i in range(5)]
            # 화면 위에서부터 1열이다. 식당은 지정한 긴 블록의 바깥쪽 끝에만 둔다.
            row_from_top = 1 + (HEIGHT - top) // BLOCK_STEP
            if row_from_top == 1 and (left, right) == LONG_BLOCK_SPANS[0]:
                selected[0] = diner
            elif 2 <= row_from_top <= 4 and (left, right) == LONG_BLOCK_SPANS[-1]:
                selected[-1] = diner
            # 같은 건물도 블록과 위치에 따라 폭이 조금씩 다르다.
            width_factors = (0.92, 1.06, 0.97, 1.08, 0.95)
            selected = [(kind, round(width * width_factors[(block_index + i * 2) % 5]), height)
                        for i, (kind, width, height) in enumerate(selected)]
            groups = [(left + 15, right - 15, selected)]
            if top < HEIGHT:
                # 도로변 장애물 앞의 공간은 건물 사이로 비워 둔다.
                center = (left + right) // 2
                split = min((2, 3), key=lambda index: max(
                    sum(width for _, width, _ in selected[:index]),
                    sum(width for _, width, _ in selected[index:])))
                groups = [(left + 15, center - ROADSIDE_GAP // 2, selected[:split]),
                          (center + ROADSIDE_GAP // 2, right - 15, selected[split:])]

        placements = []
        for start, end, buildings in groups:
            total_width = sum(width for _, width, _ in buildings) + gap * (len(buildings) - 1)
            scale = min(1.0, (end - start) / total_width)
            x = start + (end - start - total_width * scale) / 2
            for kind, width, height in buildings:
                width *= scale
                height *= scale * height_scale
                box = (x, building_bottom, x + width, building_bottom + height)
                placements.append((kind, box))
                x += width + gap * scale

        block_area = (left, building_bottom, right, max(box[3] for _, box in placements))
        for kind, box in placements:
            game_world.add_object(Building(box, player, block_area, kind), 2)

    deliveries = Deliveries(city, game_world.world[2], player.size)
    road_rules = RoadRules(city)
    font = load_font('C:/Windows/Fonts/arial.ttf', 26)

    running = True
    previous_time = get_time()
    while running:
        for event in get_events():
            if event.type == SDL_QUIT or (event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE):
                running = False
            elif event.type in (SDL_KEYDOWN, SDL_KEYUP):
                player.handle_event(event)
        current_time = get_time()
        frame_time = min(current_time - previous_time, 0.05)
        previous_time = current_time
        previous_position = player.x, player.y
        game_world.update(frame_time)
        road_rules.update(player, previous_position, pedestrians, frame_time)
        for car in police:
            car.respond(player, road_rules.crime)
        deliveries.update(player.bounds(), frame_time)
        clear_canvas()
        game_world.render()
        for pedestrian in pedestrians:
            pedestrian.draw(in_front=True)
        deliveries.draw()
        player.draw_player_marker()
        draw_game_hud(player, deliveries, road_rules)
        if not deliveries.remaining:
            font.draw(WIDTH // 2 - 140, HEIGHT // 2, 'All deliveries complete!', (255, 255, 0))
        update_canvas()
        delay(0.001)
    close_canvas()


if __name__ == '__main__':
    main()
