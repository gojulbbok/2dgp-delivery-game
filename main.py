from pico2d import (open_canvas, close_canvas, clear_canvas, update_canvas,
                    get_events, get_time, delay)
from sdl2 import (SDL_QUIT, SDL_KEYDOWN, SDL_KEYUP, SDLK_ESCAPE,
                  SDL_SetRenderDrawBlendMode, SDL_BLENDMODE_BLEND,
                  SDL_SetWindowFullscreen, SDL_WINDOW_FULLSCREEN_DESKTOP,
                  SDL_RenderSetLogicalSize, SDL_GetError)
import pico2d.pico2d as pico
import game_world
from city import City, Building, WIDTH, HEIGHT
from player import Player
from traffic import Car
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
    cars = []
    for x in (145, 185, 620, 660, 1095, 1135):
        direction = 1 if x in (145, 620, 1095) else -1
        # 시작 지점과 겹치지 않도록 첫 위치는 화면 윗부분에서 고른다.
        cars.append(Car(x, direction, random.randint(300, HEIGHT - 30)))
    for road_bottom in (105, 310, 515):
        for offset, direction in ((25, 1), (75, -1)):
            cars.append(Car(random.randint(350, WIDTH - 30), direction,
                            road_bottom + offset, horizontal=True))
    player = Player(city.obstacles, city.blocks, cars)
    game_world.add_object(city, 0)
    game_world.add_object(player, 1)
    for car in cars:
        game_world.add_object(car, 1)
    # 각 블록에 맞춰 건물을 배치하고, 긴 블록에는 작은 틈을 둔다.
    heights = (75, 90, 80, 92, 70, 85)
    for left, bottom, right, top in city.blocks:
        if top == HEIGHT:  # 맨 위 블록에는 뒤쪽 도로가 없다.
            continue
        if right - left > 200:
            middle = (left + right) // 2
            spans = [(left + 3, middle - 6), (middle + 6, right - 3)]
        else:
            spans = [(left + 3, right - 3)]
        building_bottom = bottom + int((top - bottom) * 0.45)
        block_area = (left, building_bottom, right, top + max(heights))
        for building_left, building_right in spans:
            height = heights[len(game_world.world[2]) % len(heights)]
            box = (building_left, building_bottom, building_right, top + height)
            game_world.add_object(Building(box, player, block_area), 2)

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
        clear_canvas()
        game_world.render()
        update_canvas()
        delay(0.001)
    close_canvas()


if __name__ == '__main__':
    main()
