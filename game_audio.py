import pico2d.pico2d as pico

from city import ASSETS


class GameAudio:
    # SDL_mixer 음량은 0~128이다. 배달 완료음과 충돌음이 잘 들리도록 음악은 낮게 둔다.
    music_volume = 32
    effect_volumes = {
        'scooter_start': 58,
        'traffic_alert': 44,
        'police_alert': 50,
        'route_clear': 64,
        'route_failed': 58,
    }

    def __init__(self):
        self.music = None
        self.muted = False
        self.volume = self.music_volume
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
        try:
            self.music = pico.load_music(str(ASSETS / 'avenue_rush.ogg'))
            self.music.set_volume(self.volume)
            self.music.repeat_play()
        except OSError:
            print('배경음악을 불러오지 못해 효과음만 재생합니다.')

    def set_music_volume(self, volume):
        self.volume = volume
        if self.music:
            self.music.set_volume(0 if self.muted else volume)

    def toggle_music(self):
        self.muted = not self.muted
        self.set_music_volume(self.volume)

    def play(self, name):
        if name in self.effects:
            self.effects[name].play()

    def start_ride(self):
        # 빠르게 재시작해도 직전 판의 결과음이 시동음과 겹치지 않는다.
        if pico.audio_on:
            pico.Mix_HaltChannel(-1)
        self.set_music_volume(self.music_volume)
        self.play('scooter_start')

    def show_result(self, completed):
        self.set_music_volume(14)
        self.play('route_clear' if completed else 'route_failed')

    def close(self):
        if self.music:
            self.music.stop()
            self.music = None
        if pico.audio_on:
            pico.Mix_HaltChannel(-1)
        self.effects.clear()
