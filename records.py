import os
from pathlib import Path


RECORD_PATH = Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'CurbsideRush' / 'best_time.txt'


class BestTime:
    """완주한 판의 최단 시간을 0.01초 단위로 보관한다."""

    def __init__(self, path=RECORD_PATH):
        self.path = path
        self.saved = True
        self.value = None
        try:
            value = int(path.read_text(encoding='ascii'))
            if value > 0:
                self.value = value
        except (OSError, ValueError):
            pass

    def submit(self, time_cs):
        if time_cs <= 0 or (self.value is not None and time_cs >= self.value):
            return False
        self.value = time_cs
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix('.tmp')
            temp.write_text(str(time_cs), encoding='ascii')
            temp.replace(self.path)
            self.saved = True
        except OSError:
            # 저장할 수 없는 환경에서도 이번 실행 중의 최고 기록은 유지한다.
            self.saved = False
        return True
