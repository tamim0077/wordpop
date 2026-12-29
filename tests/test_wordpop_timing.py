import json
import math

import pytest

from wordpop import build_ass
from wordpop.cli import main


def centiseconds(stamp):
    h, m, s = stamp.split(":")
    sec, cs = s.split(".")
    return 360000 * int(h) + 6000 * int(m) + 100 * int(sec) + int(cs)


def intervals(ass):
    return [(centiseconds(parts[1]), centiseconds(parts[2]))
            for line in ass.splitlines() if line.startswith("Dialogue:")
            for parts in [line.split(",", 9)]]


@pytest.mark.parametrize("style", ["pop", "clean"])
@pytest.mark.parametrize("duration", [1.006, math.nextafter(1.01, 0.0)])
def test_ass_events_remain_inside_explicit_duration(style, duration):
    words = [{"w": "alpha", "s": 0.0, "e": 0.6},
             {"w": "beta", "s": 0.6, "e": duration}]
    events = intervals(build_ass(words, duration, style=style,
                                 title="note", watermark="tag"))
    assert events
    assert all(start < end and end / 100 <= duration for start, end in events)


@pytest.mark.parametrize("style", ["pop", "clean"])
def test_short_positive_tail_never_writes_zero_length_event(style):
    ass = build_ass([{"w": "alpha", "s": 4.996, "e": 5.0}], 5.0, style=style)
    assert intervals(ass) == []


def test_no_representable_events_in_sub_centisecond_clip():
    assert intervals(build_ass([], 0.006, title="note", watermark="tag")) == []


def test_cli_explicit_duration_does_not_round_over(tmp_path):
    src = tmp_path / "synthetic.json"
    out = tmp_path / "synthetic.ass"
    src.write_text(json.dumps([{"word": "alpha", "start": 0.2, "end": 1.006}]))
    assert main([str(src), "--duration", "1.006", "-o", str(out)]) == 0
    assert all(end <= 100 and start < end for start, end in intervals(out.read_text()))


@pytest.mark.parametrize("style", ["pop", "clean"])
def test_word_after_last_representable_centisecond_is_not_backdated(style):
    ass = build_ass([{"w": "late", "s": 1.002, "e": 1.006}], 1.006, style=style)
    assert intervals(ass) == []


def test_quantization_cannot_overlap_the_preceding_adjacent_caption():
    words = [{"w": "alpha", "s": 0.2, "e": 1.004},
             {"w": "beta", "s": 1.004, "e": 1.006}]
    events = intervals(build_ass(words, 1.006))
    assert events == [(20, 100)]
