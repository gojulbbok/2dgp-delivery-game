from random import choice

import pico2d.pico2d as pico

from city import ASSETS


class GameAudio:
    # SDL_mixer 음량은 0~128이다. 배달 완료음과 충돌음이 잘 들리도록 음악은 낮게 둔다.
    music_volume = 32
    music_files = ('avenue_rush.ogg', 'green_wave.ogg', 'midnight_local.ogg')
    effect_volumes = {
        'scooter_start': 58,
        'traffic_alert': 44,
        'police_alert': 50,
        'route_clear': 64,
        'route_failed': 58,
        'rider_crash': 70,
        'delivery_success': 68,
    }

    def __init__(self):
        self.tracks = []
        self.music = None
        self.effects = {}
        if not pico.audio_on:
            return
        for name, volume in self.effect_volumes.items():
            try:
                effect = pico.load_wav(str(ASSETS / f'{name}.wav'))
                effect.set_volume(volume)
                self.effects[name] = effect
            except OSError:
                print(f'{name}.wav 효과음을 불러오지 못했습니다.')
        for filename in self.music_files:
            try:
                self.tracks.append(pico.load_music(str(ASSETS / filename)))
            except OSError:
                print(f'{filename} 배경음악을 불러오지 못했습니다.')

    def play(self, name):
        if name in self.effects:
            self.effects[name].play()

    def start_ride(self):
        # 빠르게 재시작해도 직전 판의 결과음이 시동음과 겹치지 않는다.
        if pico.audio_on:
            pico.Mix_HaltChannel(-1)
        if self.tracks:
            # 매 판 한 곡을 뽑아 반복한다. 한 곡만 로드됐을 때는 그 곡을 다시 쓴다.
            choices = [track for track in self.tracks if track is not self.music]
            self.music = choice(choices or self.tracks)
            self.music.set_volume(self.music_volume)
            self.music.repeat_play()
        self.play('scooter_start')

    def show_result(self, completed):
        if self.music:
            self.music.set_volume(14)
        self.play('route_clear' if completed else 'route_failed')

    def close(self):
        if self.music:
            self.music.stop()
            self.music = None
        self.tracks.clear()
        if pico.audio_on:
            pico.Mix_HaltChannel(-1)
        self.effects.clear()
