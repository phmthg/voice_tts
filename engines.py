"""Danh mục giọng đọc và các bộ máy tổng hợp tiếng nói (không phụ thuộc giao diện)."""
from __future__ import annotations

import asyncio
import io
import json
import os
import re
import threading
import time
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from importlib.util import find_spec
from pathlib import Path
from typing import Callable, Iterator

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "outputs"
PREVIEW_DIR = DATA_DIR / "previews"
CLONE_FILE = DATA_DIR / "user_voices_v3_turbo.json"
# vieneu lưu giọng nhân bản vào thư mục này thay vì ~/.vieneu
os.environ["VIENEU_HOME"] = str(DATA_DIR)

TURBO, NANO, KORVA, EDGE, CLONE = "turbo", "nano", "korva", "edge", "clone"
PREVIEW_TEXT = "Xin chào, đây là giọng đọc thử. Chúc bạn một ngày làm việc hiệu quả."
MAX_CHARS = 220
SENTENCE_PAUSE, PARAGRAPH_PAUSE = 0.2, 0.55
EDGE_ATTEMPTS = 3
# Chỉ hiện giọng có sẵn theo (giới tính, vùng miền) này, kể cả giọng chưa rõ vùng miền (trừ nguồn bị ẩn bên dưới).
# Đặt None để hiện tất cả.
ONLY: tuple[str, str] | None = ("Nam", "Bắc")
HIDDEN_SOURCES = {EDGE, KORVA}  # Edge: nguồn online; Korva: không ghi vùng miền, có thể là giọng miền Nam


@dataclass(frozen=True)
class Voice:
    source: str
    name: str
    gender: str = ""
    region: str = ""
    style: str = ""
    engine_id: str = ""

    @property
    def key(self) -> str:
        return f"{self.source}:{self.name}"

    @property
    def label(self) -> str:
        return " · ".join(x for x in (self.name, self.gender, self.region and f"miền {self.region}", self.style) if x)


EDGE_VOICES = [
    Voice(EDGE, "Hoài My", "Nữ", engine_id="vi-VN-HoaiMyNeural"),
    Voice(EDGE, "Nam Minh", "Nam", engine_id="vi-VN-NamMinhNeural"),
]
KORVA_VOICES = [
    Voice(KORVA, name, gender, engine_id=engine_id)
    for name, gender, engine_id in (
        ("Gia Bảo", "Nam", "gia_bao"),
        ("Hoàng Nam", "Nam", "hoang_nam"),
        ("Hữu Đạt", "Nam", "huu_dat"),
        ("Quang Huy", "Nam", "quang_huy"),
        ("Thanh Phong", "Nam", "thanh_phong"),
        ("Bảo Kim", "Nữ", "bao_kim"),
        ("Khánh Vy", "Nữ", "khanh_vy"),
        ("Ngọc Huyền", "Nữ", "ngoc_huyen"),
        ("Phương Linh", "Nữ", "phuong_linh"),
        ("Quỳnh Như", "Nữ", "quynh_nhu"),
    )
]


def _read_presets(path: Path) -> dict:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("presets", {})


def _vieneu_voices(source: str, filename: str) -> list[Voice]:
    # Đọc thẳng file danh mục trong gói để giao diện mở ngay, chưa cần nạp mô hình.
    package = Path(find_spec("vieneu").origin).parent
    voices = []
    presets = _read_presets(package / "assets" / filename)
    for name, v in sorted(presets.items(), key=lambda kv: kv[1].get("featured", 999)):
        # Mô tả có dạng "Nam · Bắc · Phong cách tự nhiên"
        gender, region, style = (v["description"].split(" · ") + ["", "", ""])[:3]
        style = re.sub(r"^(Phong cách|Giọng đọc) ", "", style)
        voices.append(Voice(source, name, gender, region, style, name))
    return voices


def list_voices() -> list[Voice]:
    clones = [Voice(CLONE, n, engine_id=n) for n in _read_presets(CLONE_FILE)]
    builtin = (
        _vieneu_voices(TURBO, "voices_v3_turbo.json")
        + _vieneu_voices(NANO, "voices_v3_nano.json")
        + KORVA_VOICES
        + EDGE_VOICES
    )
    return [v for v in builtin if _is_shown(v)] + clones


def _is_shown(voice: Voice) -> bool:
    if voice.source in HIDDEN_SOURCES:
        return False
    return ONLY is None or (voice.gender == ONLY[0] and voice.region in (ONLY[1], ""))


def find_voice(key: str) -> Voice:
    for voice in list_voices():
        if voice.key == key:
            return voice
    raise ValueError("Không tìm thấy giọng đọc này. Hãy chọn lại.")


# ── Xử lý văn bản ────────────────────────────────────────────────────────────
_ABBREVIATION = re.compile(r"(?:^|\s)(?:TP|Tp|TS|ThS|PGS|GS|BS|KS|Q|P|Tx|Mr|Mrs|Ms|Dr|\d+)\.$")
_EMOTION = re.compile(r"\[(?:cười|thở dài|hắng giọng)\]")


def _sentences(paragraph: str) -> list[str]:
    result: list[str] = []
    for part in re.split(r"(?<=[.!?…;])\s+", paragraph):
        if result and _ABBREVIATION.search(result[-1]):
            result[-1] += " " + part
        else:
            result.append(part)
    return result


def _break_long(sentence: str, limit: int) -> Iterator[str]:
    while len(sentence) > limit:
        cut = max(sentence.rfind(mark, 0, limit) + 1 for mark in (",", ":", "–"))
        if cut < limit // 3:
            cut = sentence.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        yield sentence[:cut].strip()
        sentence = sentence[cut:].strip()
    if sentence:
        yield sentence


def split_text(text: str, limit: int = MAX_CHARS) -> list[tuple[str, float]]:
    """Chia văn bản thành các đoạn ngắn, kèm số giây nghỉ sau mỗi đoạn."""
    chunks: list[tuple[str, float]] = []
    for paragraph in unicodedata.normalize("NFC", text).splitlines():
        paragraph = re.sub(r"\s+", " ", paragraph).strip()
        packed: list[str] = []
        for sentence in _sentences(paragraph):
            for piece in _break_long(sentence, limit):
                if packed and len(packed[-1]) + 1 + len(piece) <= limit:
                    packed[-1] += " " + piece
                else:
                    packed.append(piece)
        packed = [p for p in packed if any(c.isalnum() for c in p)]
        chunks += [(p, SENTENCE_PAUSE) for p in packed[:-1]]
        chunks += [(p, PARAGRAPH_PAUSE) for p in packed[-1:]]
    return chunks


# Số giây nghỉ sau mỗi câu ở kiểu đọc nhấn nhá, theo dấu kết câu.
_PAUSES = {"…": 0.8, "?": 0.6, "!": 0.5, ".": 0.45, ";": 0.35, ":": 0.4}
EXPRESSIVE_PARAGRAPH_PAUSE = 1.0
MIN_SENTENCE = 15  # câu ngắn hơn được ghép với câu sau, vì mô hình đọc câu quá ngắn không ổn định


def split_expressive(text: str, limit: int = MAX_CHARS) -> list[tuple[str, float]]:
    """Mỗi câu là một đoạn riêng, nghỉ dài ngắn theo dấu câu."""
    chunks: list[tuple[str, float]] = []
    for paragraph in unicodedata.normalize("NFC", text).splitlines():
        paragraph = re.sub(r"\s+", " ", paragraph).replace("...", "…").strip()
        merged: list[str] = []
        for sentence in _sentences(paragraph):
            if merged and len(merged[-1]) < MIN_SENTENCE:
                merged[-1] += " " + sentence
            else:
                merged.append(sentence)
        pieces = [p for s in merged for p in _break_long(s, limit) if any(c.isalnum() for c in p)]
        chunks += [(p, _PAUSES.get(p.rstrip("\"'”’)")[-1:], SENTENCE_PAUSE)) for p in pieces]
        if pieces:
            chunks[-1] = (pieces[-1], EXPRESSIVE_PARAGRAPH_PAUSE)
    return chunks


# ── Tổng hợp ─────────────────────────────────────────────────────────────────
_models: dict[str, object] = {}
_lock = threading.RLock()


def _model(source: str):
    kind = NANO if source == NANO else TURBO
    with _lock:
        if kind not in _models:
            from vieneu import Vieneu

            model = Vieneu(mode="v3nano" if kind == NANO else "v3turbo")
            if kind == TURBO:
                from apps.user_voices import load_user_voices

                load_user_voices(model)
            _models[kind] = model
        return _models[kind]


def _stretch(audio: np.ndarray, speed: float) -> np.ndarray:
    if abs(speed - 1) < 0.01:
        return audio
    import librosa

    return librosa.effects.time_stretch(audio, rate=speed)


def _edge(text: str, voice: Voice, speed: float) -> tuple[np.ndarray, int]:
    import edge_tts

    async def fetch() -> bytes:
        stream = edge_tts.Communicate(text, voice.engine_id, rate=f"{round((speed - 1) * 100):+d}%").stream()
        return b"".join([part["data"] async for part in stream if part["type"] == "audio"])

    # Dịch vụ này đôi khi ngắt kết nối; thử lại để không mất các đoạn đã đọc xong.
    for attempt in range(EDGE_ATTEMPTS):
        try:
            mp3 = asyncio.run(fetch())
            break
        except Exception as error:
            if attempt == EDGE_ATTEMPTS - 1:
                raise RuntimeError(
                    "Không gọi được dịch vụ Microsoft Edge. Hãy kiểm tra internet, đổi giọng hoặc thử lại sau."
                ) from error
            time.sleep(2 * (attempt + 1))
    audio, rate = sf.read(io.BytesIO(mp3), dtype="float32", always_2d=True)
    return audio.mean(axis=1), rate


def _korva(text: str, voice: Voice, speed: float) -> tuple[np.ndarray, int]:
    with _lock:
        if KORVA not in _models:
            from korvatts import TTS
            from sea_g2p import Normalizer

            _models[KORVA] = (TTS(), Normalizer())
        tts, normalizer = _models[KORVA]
        # KorvaTTS đọc theo ký tự nên cần đổi số, ngày tháng, đơn vị thành chữ trước.
        # Bộ chuẩn hóa đánh dấu từ tiếng Anh bằng thẻ <en>, bỏ thẻ và giữ nguyên từ.
        text = re.sub(r"</?en>", "", normalizer.normalize(re.sub(r"\bTP\.\s*", "TP ", text)))
        audio, _ = tts.synthesize(text, voice=voice.engine_id, lang="vi", speed=speed)
    return audio, tts.sample_rate


def synthesize_chunk(text: str, voice: Voice, speed: float) -> tuple[np.ndarray, int]:
    if voice.source in (EDGE, KORVA):
        text = _EMOTION.sub("", text)
        if not any(c.isalnum() for c in text):
            return np.zeros(1, dtype=np.float32), 24_000 if voice.source == EDGE else 44_100
        return (_edge if voice.source == EDGE else _korva)(text, voice, speed)
    with _lock:
        model = _model(voice.source)
        if voice.source == NANO:
            audio = model.infer(text, voice=voice.engine_id, speed=speed)
        else:
            audio = _stretch(model.infer(text, voice=voice.engine_id), speed)
    return np.asarray(audio, dtype=np.float32), model.sample_rate


def _file_name(voice: Voice, extension: str) -> str:
    ascii_name = unicodedata.normalize("NFD", voice.name.replace("đ", "d").replace("Đ", "D"))
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.encode("ascii", "ignore").decode().lower()).strip("-")
    return f"{datetime.now():%Y%m%d-%H%M%S-%f}_{voice.source}_{slug or 'giong'}.{extension}"


def render(
    text: str,
    voice: Voice,
    speed: float = 1.0,
    extension: str = "wav",
    expressive: bool = False,
    synthesize: Callable[[str, Voice, float], tuple[np.ndarray, int]] = synthesize_chunk,
) -> Iterator[tuple[int, int, Path | None]]:
    """Tạo file âm thanh. Trả về (số đoạn xong, tổng số đoạn, file); file chỉ có ở lần cuối."""
    chunks = split_expressive(text) if expressive else split_text(text)
    if not chunks:
        raise ValueError("Hãy nhập văn bản cần đọc.")
    yield 0, len(chunks), None
    parts: list[np.ndarray] = []
    rate = 0
    for index, (chunk, pause) in enumerate(chunks, 1):
        audio, rate = synthesize(chunk, voice, speed)
        parts.append(audio)
        if index < len(chunks):
            parts.append(np.zeros(int(pause * rate), dtype=np.float32))
            yield index, len(chunks), None
    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / _file_name(voice, extension)
    options = {"bitrate_mode": "CONSTANT", "compression_level": 0.5} if extension == "mp3" else {}
    sf.write(path, np.clip(np.concatenate(parts), -1, 1), rate, **options)
    yield len(chunks), len(chunks), path


def preview(voice: Voice) -> Path:
    path = PREVIEW_DIR / _file_name(voice, "wav").split("_", 1)[1]
    if voice.source == CLONE or not path.is_file():
        audio, rate = synthesize_chunk(PREVIEW_TEXT, voice, 1.0)
        PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
        sf.write(path, audio, rate)
    return path


# ── Nhân bản giọng ───────────────────────────────────────────────────────────
def save_clone(name: str, sample: str) -> Voice:
    from apps.user_voices import save_user_voice

    try:
        seconds = sf.info(sample).duration
    except sf.LibsndfileError as error:
        raise ValueError("Không đọc được file mẫu. Hãy dùng WAV, MP3, FLAC hoặc OGG.") from error
    if seconds < 3:
        raise ValueError("Đoạn mẫu quá ngắn. Hãy dùng đoạn dài 3–8 giây.")
    with _lock:
        saved = save_user_voice(_model(TURBO), name, sample)
    return find_voice(f"{CLONE}:{saved}")


def delete_clone(name: str) -> None:
    from apps.user_voices import delete_user_voice

    with _lock:
        delete_user_voice(_model(TURBO), name)
