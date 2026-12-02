import json
from types import SimpleNamespace

import pytest

from wordpop import STYLES, Style, build_ass, build_srt, build_vtt, clip_words, colour, normalize_words
from wordpop.cli import main

WORDS = [
    {"w": "no", "s": 0.5, "e": 0.8},
    {"w": "way", "s": 0.9, "e": 1.2},
    {"w": "he", "s": 1.3, "e": 1.6},
    {"w": "did", "s": 1.7, "e": 2.0},
    {"w": "that.", "s": 2.1, "e": 2.4},
    {"w": "chat", "s": 3.5, "e": 3.8},
]


def dialogues(ass, style="Cap"):
    return [l for l in ass.splitlines() if l.startswith("Dialogue:") and f",{style}," in l]


# --- words ---------------------------------------------------------------

def test_normalize_openai_segments():
    data = {"segments": [{"words": [{"word": " Hi", "start": 0.0, "end": 0.4}]},
                         {"words": [{"word": " there", "start": 0.5, "end": 0.9}]}]}
    assert normalize_words(data) == [{"w": "Hi", "s": 0.0, "e": 0.4}, {"w": "there", "s": 0.5, "e": 0.9}]


def test_normalize_deepgram_prefers_punctuated():
    data = {"results": {"channels": [{"alternatives": [{"words": [
        {"word": "hello", "punctuated_word": "Hello,", "start": 1, "end": 1.5}]}]}]}}
    assert normalize_words(data) == [{"w": "Hello,", "s": 1.0, "e": 1.5}]


def test_normalize_objects_and_ms():
    items = [SimpleNamespace(word=" yo", start=1000, end=1500), SimpleNamespace(word=" ", start=1, end=2)]
    assert normalize_words(items, ms=True) == [{"w": "yo", "s": 1.0, "e": 1.5}]


def test_normalize_rejects_missing_times():
    with pytest.raises(ValueError):
        normalize_words([{"word": "x"}])


def test_clip_words_shifts_to_zero():
    out = clip_words(WORDS, 1.0, 2.2)
    assert [w["w"] for w in out] == ["way", "he", "did", "that."]
    assert out[0]["s"] == 0.0 and out[-1]["e"] == pytest.approx(1.2)


# --- styles --------------------------------------------------------------

def test_colour():
    assert colour("#FFE14D") == "&H004DE1FF"
    assert colour("ffffff80") == "&H7FFFFFFF"
    assert colour("&h00ffffff") == "&H00FFFFFF"
    with pytest.raises(ValueError):
        colour("red")


# --- build_ass -----------------------------------------------------------

@pytest.mark.parametrize("name", list(STYLES))
def test_every_style_builds(name):
    ass = build_ass(WORDS, 5.0, style=name, title="wait for it", watermark="made with wordpop")
    assert ass.startswith("[Script Info]")
    assert "PlayResX: 1080" in ass
    assert dialogues(ass)
    assert len(dialogues(ass, "Hook")) == 1


def test_one_event_per_spoken_word_with_highlight():
    ass = build_ass(WORDS, 5.0, style="pop")
    caps = dialogues(ass)
    assert len(caps) == len(WORDS)
    assert "{\\c&H004DE1FF&}NO{\\r} WAY HE" in caps[0]


def test_lines_break_at_sentence_end_and_pause():
    ass = build_ass(WORDS, 5.0, style="clean")
    texts = [l.split(",Cap,,0,0,0,,", 1)[1] for l in dialogues(ass)]
    # max 5 words, but "that." ends a sentence and "chat" comes after a pause
    assert texts == ["no way he did that.", "chat"]


def test_custom_style_and_emoji_stripped():
    st = STYLES["pop"].replace(highlight="#FF00AA", max_words=1)
    ass = build_ass([{"w": "fire🔥", "s": 0, "e": 1}], style=st, font="Impact")
    assert "Style: Cap,Impact," in ass
    assert "{\\c&H00AA00FF&}FIRE{\\r}" in ass


def test_unknown_style_and_layout():
    with pytest.raises(ValueError):
        build_ass(WORDS, style="nope")
    with pytest.raises(ValueError):
        build_ass(WORDS, layout="nope")


def test_default_duration_and_empty():
    ass = build_ass(WORDS)
    assert dialogues(ass)[-1].split(",")[2] == "0:00:04.15"
    assert dialogues(build_ass([])) == []


def test_ass_override_chars_escaped():
    ass = build_ass([{"w": "{\\b1}x", "s": 0, "e": 1}], 1.0, style=Style(uppercase=False))
    assert "\\b1" not in ass


# --- build_srt / build_vtt -------------------------------------------------

def test_srt_numbered_cues_comma_timestamps():
    srt = build_srt(WORDS, 5.0, max_words=5, max_span=2.4)
    assert srt == (
        "1\n00:00:00,500 --> 00:00:02,750\nno way he did that.\n\n"
        "2\n00:00:03,500 --> 00:00:04,150\nchat\n\n"
    )


def test_srt_grouping_matches_ass_lines():
    # same line grouping as build_ass with the "clean" style (max 5 words, 2.4 s span)
    ass = build_ass(WORDS, 5.0, style="clean")
    ass_texts = [l.split(",Cap,,0,0,0,,", 1)[1] for l in dialogues(ass)]
    srt_texts = [block.split("\n", 2)[2].strip() for block in build_srt(WORDS, 5.0, max_words=5,
                                                                        max_span=2.4).strip().split("\n\n")]
    assert srt_texts == ass_texts == ["no way he did that.", "chat"]


def test_srt_no_per_word_highlight_or_ass_tags():
    srt = build_srt(WORDS, 5.0)
    assert "{" not in srt and "\\" not in srt
    assert srt.count("-->") == 3  # default grouping: 3 words/line, 1.6 s span


def test_vtt_header_dot_timestamps_no_numbers():
    vtt = build_vtt(WORDS, 5.0, max_words=5, max_span=2.4)
    assert vtt == (
        "WEBVTT\n\n"
        "00:00:00.500 --> 00:00:02.750\nno way he did that.\n\n"
        "00:00:03.500 --> 00:00:04.150\nchat\n\n"
    )


def test_srt_vtt_empty_and_default_duration():
    assert build_srt([]) == ""
    assert build_vtt([]) == "WEBVTT\n\n"
    # default duration = last word end + 0.35 s, same as build_ass
    assert build_srt(WORDS).rstrip().endswith("chat")
    assert "00:00:03,500 --> 00:00:04,150" in build_srt(WORDS)


# --- cli -----------------------------------------------------------------

def test_cli_writes_file(tmp_path):
    src = tmp_path / "t.json"
    src.write_text(json.dumps({"words": WORDS}))
    out = tmp_path / "c.ass"
    assert main([str(src), "-o", str(out), "--style", "beast", "--start", "1", "--end", "3"]) == 0
    text = out.read_text(encoding="utf-8")
    assert "Luckiest Guy" in text and "Dialogue:" in text


def test_cli_format_srt_and_vtt(tmp_path):
    src = tmp_path / "t.json"
    src.write_text(json.dumps({"words": WORDS}))
    srt_path = tmp_path / "c.srt"
    assert main([str(src), "-o", str(srt_path), "--format", "srt"]) == 0
    srt = srt_path.read_text(encoding="utf-8")
    assert srt.startswith("1\n00:00:00,500 --> ") and "Dialogue:" not in srt
    vtt_path = tmp_path / "c.vtt"
    assert main([str(src), "-o", str(vtt_path), "--format", "vtt"]) == 0
    vtt = vtt_path.read_text(encoding="utf-8")
    assert vtt.startswith("WEBVTT\n\n00:00:00.500 --> ") and "Dialogue:" not in vtt


def test_cli_video_needs_ass_format(tmp_path):
    src = tmp_path / "t.json"
    src.write_text(json.dumps({"words": WORDS}))
    with pytest.raises(SystemExit):
        main([str(src), "--format", "srt", "--video", "in.mp4", "--out", "out.mp4"])
