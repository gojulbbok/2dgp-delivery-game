from ctypes import memmove, string_at
from os import fsencode

from pico2d import Image
import pico2d.pico2d as pico
from sdl2 import (SDL_BLENDMODE_BLEND, SDL_ConvertSurfaceFormat,
                  SDL_CreateRGBSurfaceWithFormat, SDL_CreateTextureFromSurface,
                  SDL_FreeSurface, SDL_PIXELFORMAT_RGBA32, SDL_SetTextureBlendMode)
from sdl2.sdlimage import IMG_Load

from city import ASSETS


TILE_WIDTH, TILE_HEIGHT = 18, 24
FRAME_COUNT = 7
OUTFITS = (
    ((218, 104, 43), (48, 67, 111)),
    ((77, 172, 125), (75, 67, 55)),
    ((80, 153, 207), (73, 76, 89)),
    ((188, 73, 112), (57, 71, 94)),
    ((222, 186, 91), (73, 58, 83)),
    ((159, 118, 213), (47, 85, 79)),
)


def read_sprite_pixels(filename):
    loaded = IMG_Load(fsencode(ASSETS / filename))
    if not loaded:
        raise RuntimeError(f'Could not load {filename}')
    surface = SDL_ConvertSurfaceFormat(loaded, SDL_PIXELFORMAT_RGBA32, 0)
    SDL_FreeSurface(loaded)
    if not surface:
        raise RuntimeError(f'Could not read pixels from {filename}')
    try:
        info = surface.contents
        return string_at(info.pixels, info.pitch * info.h), info.pitch, info.h
    finally:
        SDL_FreeSurface(surface)


def sample_frame(source, clip):
    pixels, pitch, image_height = source
    left, bottom, width, height = clip
    top = image_height - bottom - height
    draw_width = round(TILE_HEIGHT * width / height)
    padding = (TILE_WIDTH - draw_width) // 2
    frame = []
    for y in range(TILE_HEIGHT):
        source_y = top + y * height // TILE_HEIGHT
        row = bytearray(TILE_WIDTH * 4)
        for x in range(draw_width):
            source_x = left + x * width // draw_width
            offset = source_y * pitch + source_x * 4
            target = (padding + x) * 4
            row[target:target + 4] = pixels[offset:offset + 4]
        frame.append(row)
    return frame


def recolor_clothes(row, y, jacket, trousers):
    for index in range(0, len(row), 4):
        red, green, blue, alpha = row[index:index + 4]
        if not alpha:
            continue
        if 8 <= y <= 17 and red > 50 and red > green * 1.38 and green > blue * 1.3:
            target, shade = jacket, min(1.14, red / 195)
        elif 13 <= y <= 21 and blue > red * 1.12 and blue > green * 1.08 and blue < 155:
            target, shade = trousers, min(1.28, blue / 75)
        else:
            continue
        row[index:index + 3] = bytes(min(255, round(value * shade)) for value in target)


def make_pedestrian_images(original_clips, extra_side_clips):
    original = read_sprite_pixels('pedestrian_orange_v1.png')
    extra = read_sprite_pixels('pedestrian_walk_extra_v1.png')
    poses = []
    for direction, clips in enumerate(original_clips):
        idle, contact_a, contact_b = (sample_frame(original, clip) for clip in clips)
        if direction == 0:
            passing, settle, high_step = (sample_frame(extra, clip) for clip in extra_side_clips)
            poses.append((idle, contact_a, settle, passing, contact_b, high_step, idle))
        else:
            poses.append((idle, contact_a, contact_b))

    images = []
    for jacket, trousers in OUTFITS:
        surface = SDL_CreateRGBSurfaceWithFormat(
            0, TILE_WIDTH * FRAME_COUNT, TILE_HEIGHT * 3, 32, SDL_PIXELFORMAT_RGBA32)
        if not surface:
            raise RuntimeError('Could not create pedestrian sprite sheet')
        try:
            info = surface.contents
            for direction, frames in enumerate(poses):
                for y in range(TILE_HEIGHT):
                    # 모든 프레임에 원본 머리와 얼굴을 그대로 쓴다.
                    scanline = bytearray()
                    for frame in frames:
                        row = frames[0][y][:] if y < 8 else frame[y][:]
                        recolor_clothes(row, y, jacket, trousers)
                        scanline.extend(row)
                    address = info.pixels + (direction * TILE_HEIGHT + y) * info.pitch
                    memmove(address, bytes(scanline), len(scanline))
            texture = SDL_CreateTextureFromSurface(pico.renderer, surface)
            if not texture:
                raise RuntimeError('Could not create pedestrian texture')
            SDL_SetTextureBlendMode(texture, SDL_BLENDMODE_BLEND)
            images.append(Image(texture))
        finally:
            SDL_FreeSurface(surface)
    return images
