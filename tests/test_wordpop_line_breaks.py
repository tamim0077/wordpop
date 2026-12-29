import json

import pytest

from wordpop import Style, build_ass
from wordpop.cli import main


@pytest.mark.parametrize("separator", ["\r", "\r\n", "\v", "\f", "\x85", "\u2028", "\u2029"])
def test_ass_events_remain_single_lines(separator):
    break_text = "alpha" + separator + "beta"
    ass = build_ass([{"w": break_text, "s": 0.0, "e": 1.0}], 1.0,
                    style=Style(uppercase=False), title=break_text, watermark=break_text)
    events = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
    assert len(events) == 3
    assert all("alpha beta" in line.lower() for line in events)


def test_cli_preserves_neutral_words_across_crlf(tmp_path):
    src = tmp_path / "synthetic.json"
    out = tmp_path / "synthetic.ass"
    src.write_text(json.dumps([{"word": "alpha\rbeta", "start": 0.0, "end": 1.0}]))
    assert main([str(src), "--duration", "1.0", "-o", str(out)]) == 0
    events = [line for line in out.read_text().splitlines() if line.startswith("Dialogue:")]
    assert len(events) == 1
    assert "ALPHA BETA" in events[0]
