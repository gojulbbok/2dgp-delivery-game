from pico2d import (open_canvas, close_canvas, clear_canvas, update_canvas,
                    get_events, get_time, delay, draw_rectangle, load_font)
from sdl2 import (SDL_QUIT, SDL_KEYDOWN, SDL_KEYUP, SDLK_ESCAPE,
                  SDL_SetRenderDrawBlendMode, SDL_BLENDMODE_BLEND,
                  SDL_SetWindowFullscreen, SDL_WINDOW_FULLSCREEN_DESKTOP,
                  SDL_RenderSetLogicalSize, SDL_GetError)
import pico2d.pico2d as pico
import game_world
from city import City, Building, WIDTH, HEIGHT, STREET_HEIGHT, STREET_LANE_OFFSET, overlaps
from player import Player
from traffic import Car, TurningCar, POLICE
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
    avenue_lanes = (145, 185, 620, 660, 1095, 1135)
    avenue_models = (0, 1, 2, POLICE, POLICE, 0)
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
        else:
            cars.append(Car(x, direction, random.randint(300, HEIGHT - 30),
                            model=model, city=city))

    street_lanes = ((lane_offset, 1), (STREET_HEIGHT - lane_offset, -1))
    street_models = ((0, 2), (1, POLICE), (2, 0), (POLICE, 1))
    for row, (road_bottom, models) in enumerate(zip(city.street_bottoms, street_models)):
        for (offset, direction), model in zip(street_lanes, models):
            y = road_bottom + offset
            if row == 2 and direction == 1:
                cars.append(TurningCar(990, direction, y, horizontal=True, model=model,
                                       city=city, turn='left', junction=2, exit_lane=1135))
            elif row == 3 and direction == -1:
                cars.append(TurningCar(765, direction, y, horizontal=True, model=model,
                                       city=city, turn='right', junction=1, exit_lane=660))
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
                        model=(index + 1) % (POLICE + 1), city=city))

    player = Player(city.obstacles, city.blocks, cars)
    game_world.add_object(city, 0)
    game_world.add_object(player, 1)
    for car in cars:
        game_world.add_object(car, 1)
    # 건물 폭을 기준으로 배치하고 건물 사이 간격을 일정하게 유지한다.
    building_types = (('brick', 70, 129), ('apartment', 96, 145),
                      ('store', 98, 125), ('cafe', 76, 135),
                      ('tall_brick', 76, 150), ('green_store', 98, 137))
    for block_index, (left, bottom, right, _) in enumerate(city.blocks):
        count = 4 if right - left > 200 else 1
        selected = [building_types[(block_index * 2 + i) % len(building_types)]
                    for i in range(count)]
        # 같은 건물도 블록과 위치에 따라 폭이 조금씩 다르다.
        width_factors = (0.92, 1.06, 0.97, 1.08, 0.95)
        selected = [(kind, round(width * width_factors[(block_index + i * 2) % 5]), height)
                    for i, (kind, width, height) in enumerate(selected)]
        gap = 2
        total_width = sum(width for _, width, _ in selected) + gap * (count - 1)
        # 건물이 블록보다 넓을 때에만 비율을 유지하며 축소한다.
        scale = min(1.0, (right - left - 30) / total_width)
        x = left + (right - left - total_width * scale) / 2
        building_bottom = bottom + 32
        # 좁아진 가로 도로에서는 지붕 위로 도로의 일부가 보이게 한다.
        height_scale = 0.72
        roof_height = max(height for _, _, height in selected) * scale * height_scale
        block_area = (left, building_bottom, right, building_bottom + roof_height)
        for kind, width, height in selected:
            width *= scale
            height *= scale * height_scale
            box = (x, building_bottom, x + width, building_bottom + height)
            game_world.add_object(Building(box, player, block_area, kind), 2)
            x += width + gap * scale

    # 시작 지점 오른쪽의 도로에 첫 배달지를 둔다.
    first_street = city.street_bottoms[0]
    delivery_area = (238, first_street + 37, 272, first_street + 58)
    delivery_complete = False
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
        game_world.update(frame_time)
        if not delivery_complete:
            if overlaps(player.bounds(), delivery_area):
                delivery_complete = True
        clear_canvas()
        game_world.render()
        player.draw_player_marker()
        draw_rectangle(11, HEIGHT - 43, 211, HEIGHT - 10, 32, 36, 40, 228, filled=True)
        if not delivery_complete:
            draw_rectangle(*delivery_area, 255, 219, 109, 255)
            font.draw(20, HEIGHT - 35, 'Deliveries: 0 / 1', (255, 255, 255))
        else:
            font.draw(20, HEIGHT - 35, 'Deliveries: 1 / 1', (255, 255, 255))
            font.draw(WIDTH // 2 - 125, HEIGHT // 2, 'Delivery complete!', (255, 255, 0))
        update_canvas()
        delay(0.001)
    close_canvas()


if __name__ == '__main__':
    main()
