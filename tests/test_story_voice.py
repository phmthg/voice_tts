import json

import numpy as np
import pytest
import soundfile as sf

import story_voice as sv


def cue(i, scene, key, text="Xin chào."):
    return {"cue_id": f"{scene}_{i:03d}_{key}", "scene_id": scene, "speaker": key, "voice_key": key, "text": text}


CUES = [cue(1, "S01", "a"), cue(2, "S01", "b"), cue(3, "S02", "a")]


def make_folder(tmp_path, overrides=None):
    (tmp_path / "voice").mkdir()
    (tmp_path / "voice/voice_cues.json").write_text(json.dumps(CUES), encoding="utf-8")
    if overrides:
        (tmp_path / "voice/voice_overrides.json").write_text(json.dumps(overrides), encoding="utf-8")
    return tmp_path


def test_select_scene_and_range():
    assert sv.select(CUES, "S01") == CUES[:2]
    assert sv.select(CUES, "S01_002-S02_003") == CUES[1:]
    with pytest.raises(ValueError):
        sv.select(CUES, "S99")


def test_word_error():
    assert sv.word_error("Thầy Lợn, ai?", "thầy lợn ai") == 0
    assert sv.word_error("một hai ba bốn", "một hai năm") == 0.5
    assert sv.word_error("Bảy giờ ba mươi phút, năm trăm chai", "7h 30 phút, 500 chai") == 0


def test_every_channel_role_exists():
    for key, role in json.loads(sv.CAST_FILE.read_text(encoding="utf-8")).items():
        if not key.startswith("_") and not role["voice"].startswith(sv.MIXED):
            assert sv.voice_for(role["voice"])


def test_generate_timeline_and_resume(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(sv, "read_line", lambda t, r: calls.append(r) or np.full(sv.RATE, 0.1, dtype=np.float32))
    folder = make_folder(tmp_path, {"S01_001_a": {"pause_after": 2.0, "role": {"speed": 0.9}}})
    out = folder / "audio"
    cast = {"a": {"speed": 1.0}, "b": {}}
    master = sv.generate(sv.load_cues(folder), cast, out)
    line = json.loads((out / "voice_timeline.json").read_text(encoding="utf-8"))
    assert [c["start"] for c in line] == [0, 3.0, pytest.approx(4 + sv.NEW_SCENE)]
    assert calls[0] == {"speed": 0.9} and len(list((out / "lines").glob("*.mp3"))) == 3
    assert sf.info(master).duration == pytest.approx(line[-1]["end"], abs=0.1)
    sv.generate(sv.load_cues(folder), cast, out)
    assert len(calls) == 3


def test_speed_and_pitch_keep_tone():
    tone = 0.3 * np.sin(2 * np.pi * 200 * np.arange(2 * sv.RATE) / sv.RATE).astype(np.float32)
    fast = sv.change_speed(tone, 1.25)
    assert len(fast) / sv.RATE == pytest.approx(1.6, abs=0.06)
    middle = fast[sv.RATE // 4 : sv.RATE // 4 + sv.RATE]
    assert np.argmax(np.abs(np.fft.rfft(middle))) == pytest.approx(200, abs=3)
    assert np.abs(sv.polish(tone, sv.RATE, pitch=2, speed=1.2, gain=6)).max() <= sv.PEAK


def test_missing_role_and_unknown_override(tmp_path):
    with pytest.raises(ValueError):
        sv.generate(CUES, {"a": {}}, tmp_path)
    with pytest.raises(ValueError):
        sv.load_cues(make_folder(tmp_path, {"S99": {}}))
