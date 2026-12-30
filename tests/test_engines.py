import numpy as np
import pytest
import soundfile as sf

import engines as eng


def test_only_northern_male_voices_by_default():
    voices = [v for v in eng.list_voices() if v.source != eng.CLONE]
    assert len(voices) == 14
    assert {(v.gender, v.region) for v in voices} == {("Nam", "Bắc")}
    assert {v.source for v in voices} == {eng.TURBO, eng.NANO}


def test_catalog_has_all_sources(monkeypatch):
    monkeypatch.setattr(eng, "ONLY", None)
    monkeypatch.setattr(eng, "HIDDEN_SOURCES", set())
    voices = eng.list_voices()
    count = lambda s: sum(v.source == s for v in voices)
    assert (count(eng.TURBO), count(eng.NANO), count(eng.KORVA), count(eng.EDGE)) == (25, 11, 10, 2)
    assert len({v.key for v in voices}) == len(voices)
    builtin = [v for v in voices if v.source != eng.CLONE]
    assert {v.gender for v in builtin} == {"Nam", "Nữ"}
    assert {v.region for v in builtin if v.source not in (eng.EDGE, eng.KORVA)} == {"Bắc", "Trung", "Nam"}


def test_split_keeps_every_word_and_respects_limit():
    text = "Câu một ngắn. " * 40 + "\n\n" + "từ " * 300 + "\n" + "x" * 500
    chunks = eng.split_text(text)
    assert all(len(c) <= eng.MAX_CHARS for c, _ in chunks)
    assert "".join("".join(c.split()) for c, _ in chunks) == "".join(text.split())


def test_split_pauses_abbreviations_and_noise():
    assert eng.split_text("Một.\n---\n\nHai.") == [("Một.", eng.PARAGRAPH_PAUSE), ("Hai.", eng.PARAGRAPH_PAUSE)]
    assert eng._sentences("Tôi ở TP. Hồ Chí Minh. Còn bạn?") == ["Tôi ở TP. Hồ Chí Minh.", "Còn bạn?"]
    assert eng.split_text("  \n ") == []


@pytest.mark.parametrize("extension", ["wav", "mp3"])
def test_render_writes_file(tmp_path, monkeypatch, extension):
    monkeypatch.setattr(eng, "OUTPUT_DIR", tmp_path)
    tone = lambda *_: (np.full(24000, 0.1, dtype=np.float32), 24000)
    steps = list(eng.render("Một.\nHai.", eng.EDGE_VOICES[0], 1.0, extension, synthesize=tone))
    assert [s[:2] for s in steps] == [(0, 2), (1, 2), (2, 2)]
    path = steps[-1][2]
    assert path.name.endswith(f"_edge_hoai-my.{extension}")
    assert sf.info(path).duration == pytest.approx(2 + eng.PARAGRAPH_PAUSE, abs=0.1)


def test_expressive_split_pauses_by_punctuation():
    text = "Ông lão ngồi rất lặng... Con đã về thật rồi sao?\nVâng. Con đã về đến nhà rồi."
    assert eng.split_expressive(text) == [
        ("Ông lão ngồi rất lặng…", 0.8),
        ("Con đã về thật rồi sao?", eng.EXPRESSIVE_PARAGRAPH_PAUSE),
        ("Vâng. Con đã về đến nhà rồi.", eng.EXPRESSIVE_PARAGRAPH_PAUSE),
    ]


def test_render_rejects_empty_text():
    with pytest.raises(ValueError):
        next(eng.render("", eng.EDGE_VOICES[0]))
