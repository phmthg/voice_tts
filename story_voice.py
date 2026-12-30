"""Tạo voice nhiều nhân vật từ voice/voice_cues.json của một production folder.

Ví dụ:
  uv run python story_voice.py ../story_009 --cues S01_001-S01_005 --out-dir ../story_009/audio/thu
  uv run python story_voice.py ../story_009
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import soundfile as sf

import engines as eng

RATE = 48_000
CAST_FILE = eng.ROOT / "story_cast.json"
PEAK = 10 ** (-1.5 / 20)
TARGET_RMS = 10 ** (-20 / 20)
GOOD_ENOUGH = 0.1  # tỷ lệ từ sai khi Whisper nghe lại
DESIGNED = "design"  # giọng nhân vật tổng hợp, mẫu nằm trong character_voices/
MIXED = "mix"  # pha hai giọng VieNeu, xem mix_voice
DESIGN_DIR = eng.ROOT / "character_voices"
_whisper = None
SAME_SPEAKER, NEW_SPEAKER, NEW_SCENE = 0.35, 0.3, 0.9


def load_cues(folder: Path) -> list[dict]:
    cues = json.loads((folder / "voice" / "voice_cues.json").read_text(encoding="utf-8"))
    ids = [c["cue_id"] for c in cues]
    if len(set(ids)) != len(ids):
        raise ValueError("voice_cues.json có cue_id bị trùng.")
    # Tùy chọn: chỉnh riêng từng câu mà không sửa kịch bản đã duyệt.
    # {"S13_110_cow_1": {"pause_after": 0.9, "tts_text": "...", "role": {"speed": 0.9}}}
    extra = folder / "voice" / "voice_overrides.json"
    if extra.is_file():
        changes = json.loads(extra.read_text(encoding="utf-8"))
        if unknown := changes.keys() - set(ids):
            raise ValueError(f"voice_overrides.json có cue lạ: {', '.join(sorted(unknown))}")
        cues = [{**c, **changes.get(c["cue_id"], {})} for c in cues]
    return cues


def select(cues: list[dict], spec: str | None) -> list[dict]:
    """'S01,S03_009-S03_012': cảnh, cue, hoặc khoảng cue; so khớp theo phần đầu của cue_id."""
    if not spec:
        return cues
    ids = [c["cue_id"] for c in cues]
    keep: set[int] = set()
    for part in spec.split(","):
        first, _, last = part.strip().partition("-")
        start = [i for i, x in enumerate(ids) if x.startswith(first)]
        end = [i for i, x in enumerate(ids) if x.startswith(last or first)]
        if not start or not end:
            raise ValueError(f"Không tìm thấy cue: {part}")
        keep.update(range(start[0], end[-1] + 1))
    return [cues[i] for i in sorted(keep)]


def voice_for(key: str) -> eng.Voice:
    """Tìm trong toàn bộ danh mục, không phụ thuộc bộ lọc của giao diện."""
    source, _, name = key.partition(":")
    if source == eng.EDGE:
        raise ValueError("Giọng Edge gửi văn bản ra ngoài, không dùng trong workflow này.")
    pool = {
        eng.TURBO: lambda: eng._vieneu_voices(eng.TURBO, "voices_v3_turbo.json"),
        eng.NANO: lambda: eng._vieneu_voices(eng.NANO, "voices_v3_nano.json"),
        eng.KORVA: lambda: eng.KORVA_VOICES,
        eng.CLONE: lambda: [eng.Voice(eng.CLONE, n, engine_id=n) for n in eng._read_presets(eng.CLONE_FILE)],
    }
    for voice in pool.get(source, list)():
        if voice.name == name:
            return voice
    raise ValueError(f"Không có giọng {key!r}")


def read_line(text: str, role: dict) -> np.ndarray:
    """Đọc thử tối đa `takes` bản, dừng khi nghe lại đúng lời, giữ bản ít sai nhất."""
    takes = role.get("takes", 3)
    best, best_error = None, 9.0
    for _ in range(takes):
        audio = _read_once(text, role)
        error = word_error(text, transcribe(audio)) if takes > 1 else 0.0
        if error < best_error:
            best, best_error = audio, error
        if best_error <= GOOD_ENOUGH:
            break
    return best


_DIGITS = "không một hai ba bốn năm sáu bảy tám chín".split()


def _spell(number: int) -> str:
    """Whisper hay ghi số bằng chữ số; đổi 0–999 thành chữ để so với kịch bản."""
    if number > 999:
        return str(number)
    hundreds, rest = divmod(number, 100)
    tens, unit = divmod(rest, 10)
    words = [_DIGITS[hundreds], "trăm"] if hundreds else []
    if tens:
        words += ["mười"] if tens == 1 else [_DIGITS[tens], "mươi"]
    elif hundreds and unit:
        words.append("lẻ")
    if unit or not number:
        words.append(_DIGITS[unit])
    return " ".join(words)


def _words(text: str) -> list[str]:
    text = re.sub(r"(\d+)h\b", r"\1 giờ", unicodedata.normalize("NFC", text).lower())
    text = re.sub(r"\d+", lambda m: f" {_spell(int(m[0]))} ", text)
    return re.findall(r"\w+", text)


def word_error(expected: str, heard: str) -> float:
    a, b = _words(expected), _words(heard)
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (x != y))
    return row[-1] / max(1, len(a))


def transcribe(audio: np.ndarray) -> str:
    global _whisper
    import librosa

    if _whisper is None:
        from faster_whisper import WhisperModel

        _whisper = WhisperModel("small", device="cpu", compute_type="int8")
    sound = librosa.resample(audio, orig_sr=RATE, target_sr=16_000)
    segments, _ = _whisper.transcribe(sound, language="vi", beam_size=5, condition_on_previous_text=False)
    return " ".join(s.text for s in segments)


def _read_once(text: str, role: dict) -> np.ndarray:
    speed = role.get("speed", 1.0)
    source, _, name = role["voice"].partition(":")
    voice = None if source in (DESIGNED, MIXED) else voice_for(role["voice"])
    if voice is None or voice.source in (eng.TURBO, eng.CLONE):
        with eng._lock:
            model = eng._model(eng.TURBO)
            if voice:
                who = {"voice": voice.engine_id}
            elif source == MIXED:
                who = {"voice": mix_voice(model, name)}
            else:
                who = {"ref_audio": str(DESIGN_DIR / f"{name}.wav"), "denoise": False}
            audio = model.infer(text, temperature=role.get("temperature", 0.8), **who)
        audio, rate = np.asarray(audio, dtype=np.float32), model.sample_rate
    else:
        audio, rate = eng.synthesize_chunk(text, voice, 1.0)
    return polish(audio, rate, role.get("pitch", 0), speed, role.get("gain", 0), role.get("max_pause"))


def mix_voice(model, spec: str) -> dict:
    """'Adam bựa+Hải Đăng@0.4': cách đọc của giọng đầu, âm sắc pha 40% giọng sau."""
    base, _, rest = spec.partition("+")
    other, _, share = rest.partition("@")
    first, second = model.get_preset_voice(base), model.get_preset_voice(other)
    a, b = (np.asarray(v["speaker_emb"], dtype=np.float32) for v in (first, second))
    weight = float(share or 0.5)
    mixed = (1 - weight) * a + weight * b
    mixed *= ((1 - weight) * np.linalg.norm(a) + weight * np.linalg.norm(b)) / np.linalg.norm(mixed)
    return {**first, "speaker_emb": mixed}


def change_speed(audio: np.ndarray, speed: float) -> np.ndarray:
    """WSOLA: ghép các đoạn sóng khớp nhau, tiếng nói ít bị rè hơn phase vocoder."""
    size, reach = RATE * 30 // 1000, RATE * 8 // 1000
    hop = size // 2
    if abs(speed - 1) < 0.01 or len(audio) < size * 4:
        return audio
    window = np.hanning(size + 1)[:size].astype(np.float32)
    count = int((len(audio) - size - 2 * reach - hop) / (hop * speed))
    source = np.pad(audio, (reach, size + reach + hop))
    result = np.zeros(count * hop + size, dtype=np.float32)
    position = reach
    for i in range(count):
        if i:
            target = source[position + hop : position + hop + size]
            begin = int(i * hop * speed)
            region = source[begin : begin + size + 2 * reach]
            energy = np.convolve(region**2, np.ones(size, dtype=np.float32), "valid")
            score = np.fft.irfft(np.fft.rfft(region, 2 * len(region)) * np.conj(np.fft.rfft(target, 2 * len(region))))
            position = begin + int(np.argmax(score[: 2 * reach + 1] / np.sqrt(energy[: 2 * reach + 1] + 1e-6)))
        result[i * hop : i * hop + size] += source[position : position + size] * window
    return result


def shorten_pauses(audio: np.ndarray, longest: float) -> np.ndarray:
    import librosa

    spans = librosa.effects.split(audio, top_db=38, frame_length=1024, hop_length=256)
    half, pieces, cursor = int(longest * RATE / 2), [], 0
    for (_, end), (start, _) in zip(spans[:-1], spans[1:]):
        if start - end > 2 * half:
            pieces.append(audio[cursor : end + half])
            cursor = start - half
    return np.concatenate([*pieces, audio[cursor:]])


def polish(
    audio: np.ndarray, rate: int, pitch: float = 0, speed: float = 1.0, gain: float = 0, max_pause: float | None = None
) -> np.ndarray:
    """Đưa về 48 kHz, cắt im lặng hai đầu, cân âm lượng, không để vỡ tiếng."""
    import librosa

    if rate != RATE:
        audio = librosa.resample(audio, orig_sr=rate, target_sr=RATE)
    if max_pause:
        audio = shorten_pauses(audio, max_pause)
    # Đổi cao độ bằng cách phát nhanh/chậm rồi bù lại tốc độ: âm sắc đổi theo, nghe như người khác.
    ratio = 2 ** (pitch / 12)
    audio = change_speed(audio, speed / ratio)
    if pitch:
        audio = librosa.resample(audio, orig_sr=round(RATE * ratio), target_sr=RATE)
    _, (start, end) = librosa.effects.trim(audio, top_db=42)
    # Chừa 0,12 giây đầu câu: phụ âm đ, t, th rất nhỏ, cắt sát sẽ mất tiếng.
    audio = audio[max(0, start - RATE * 12 // 100) : end + RATE // 10]
    loud = librosa.feature.rms(y=audio)[0]
    level = np.sqrt(np.mean(loud[loud > loud.max() * 0.1] ** 2)) if loud.max() > 0 else 0
    if level > 0:
        audio = audio * min(TARGET_RMS / level, PEAK / np.abs(audio).max())
    if gain:  # to hơn mà không vỡ tiếng
        audio = PEAK * np.tanh(audio * 10 ** (gain / 20) / PEAK)
    fade = min(len(audio) // 2, RATE // 100)
    if fade:
        audio[:fade] *= np.linspace(0, 1, fade)
        audio[-fade:] *= np.linspace(1, 0, fade)
    return audio.astype(np.float32)


def gap_after(cue: dict, following: dict, scale: float = 1.0) -> float:
    """scale chỉ áp dụng cho khoảng nghỉ mặc định, không đổi pause_after đã chỉnh tay."""
    if "pause_after" in cue:
        return float(cue["pause_after"])
    if cue["scene_id"] != following["scene_id"]:
        return NEW_SCENE * scale
    return scale * (SAME_SPEAKER if cue["voice_key"] == following["voice_key"] else NEW_SPEAKER)


def write_mp3(path: Path, audio: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, audio, RATE, bitrate_mode="CONSTANT", compression_level=0.2)


def generate(cues: list[dict], cast: dict, out: Path, force: bool = False) -> Path:
    missing = {c["voice_key"] for c in cues} - cast.keys()
    if missing:
        raise ValueError(f"Chưa phân vai cho: {', '.join(sorted(missing))}")
    parts, timeline, cursor = [], [], 0.0
    for index, cue in enumerate(cues):
        wav = out / "wav" / f"{cue['cue_id']}.wav"
        if force or not wav.is_file():
            wav.parent.mkdir(parents=True, exist_ok=True)
            sf.write(wav, read_line(cue.get("tts_text", cue["text"]), {**cast[cue["voice_key"]], **cue.get("role", {})}), RATE)
        audio, _ = sf.read(wav, dtype="float32")
        write_mp3(out / "lines" / f"{cue['cue_id']}.mp3", audio)
        gap = gap_after(cue, cues[index + 1], cast.get("_gap", 1.0)) if index + 1 < len(cues) else 0
        length = len(audio) / RATE
        timeline.append({**{k: cue[k] for k in ("cue_id", "scene_id", "speaker", "text")},
                         "start": round(cursor, 3), "end": round(cursor + length, 3)})
        parts += [audio, np.zeros(round(gap * RATE), dtype=np.float32)]
        cursor += length + round(gap * RATE) / RATE
        print(f"[{index + 1}/{len(cues)}] {cue['cue_id']} {length:.1f}s", flush=True)
    write_mp3(out / "voice_master.mp3", np.concatenate(parts))
    (out / "voice_timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    return out / "voice_master.mp3"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--cues", help="chỉ đọc các cảnh/cue này, ví dụ S01,S03_009-S03_012")
    parser.add_argument("--cast", type=Path, default=CAST_FILE)
    parser.add_argument("--out-dir", type=Path, help="mặc định: <folder>/audio")
    parser.add_argument("--force", action="store_true", help="đọc lại cả câu đã có")
    args = parser.parse_args()
    cast = json.loads(args.cast.read_text(encoding="utf-8"))
    cues = select(load_cues(args.folder), args.cues)
    print(generate(cues, cast, args.out_dir or args.folder / "audio", args.force))


if __name__ == "__main__":
    main()
