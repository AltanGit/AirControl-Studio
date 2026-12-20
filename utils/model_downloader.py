"""Google'ın sürüm sabitli el modelini indirir, doğrular ve atomik olarak kurar."""
from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import URLError
from urllib.request import urlopen

from core.config_manager import ROOT

MODEL = ROOT / "models" / "hand_landmarker.task"
URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
       "hand_landmarker/float16/1/hand_landmarker.task")
SIZE = 7_819_105
DIGEST = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"


def valid(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size != SIZE:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == DIGEST


def ensure_model(progress: Callable[[int], None], stopped: Callable[[], bool],
                 path: Path = MODEL) -> Path:
    temp: Path | None = None
    try:
        if valid(path):
            progress(100)
            return path
        path.parent.mkdir(parents=True, exist_ok=True)
        progress(0)
        for attempt in range(2):
            if stopped():
                raise InterruptedError
            try:
                with NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as dst:
                    temp = Path(dst.name)
                    with urlopen(URL, timeout=6) as src:
                        while block := src.read(65536):
                            if stopped():
                                raise InterruptedError
                            dst.write(block)
                            if dst.tell() > SIZE:
                                raise ValueError("Beklenmeyen model boyutu.")
                            progress(min(99, dst.tell() * 100 // SIZE))
                if not valid(temp):
                    raise ValueError("İndirilen modelin bütünlük denetimi başarısız.")
                temp.replace(path)
                progress(100)
                return path
            except InterruptedError:
                raise
            except (URLError, TimeoutError, ConnectionError, ValueError) as exc:
                if attempt:
                    raise RuntimeError("Model indirilemedi veya doğrulanamadı. İnternet "
                                       "bağlantısını kontrol edip yeniden deneyin.") from exc
                time.sleep(0.25)
            finally:
                if temp is not None:
                    temp.unlink(missing_ok=True)
        raise RuntimeError("Model hazırlanamadı.")
    except InterruptedError:
        raise
    except OSError as exc:
        raise RuntimeError("Model alınamadı. İnternet bağlantısını ve models klasörünün "
                           "yazma iznini kontrol edin.") from exc
