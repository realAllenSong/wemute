"""The verdict of tools/stability.py: it must fail on what a user would notice."""

import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("stability", Path(__file__).resolve().parents[1] / "tools/stability.py")
stability = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stability)
STEADY = [(60, 50)] * 9


def test_a_steady_run_passes():
    assert stability.verdict([10.0] * 9, STEADY, []) == []


def test_it_fails_on_problems_slowdown_growth_and_too_few_rounds():
    assert stability.verdict([10.0] * 9, STEADY, ["x"]) == ["x"]
    assert "slows down" in stability.verdict([10.0] * 6 + [20.0] * 3, STEADY, [])[0]
    assert "grows" in stability.verdict([10.0] * 9, [(60, 50), (160, 50)], [])[0]
    assert "files open" in stability.verdict([10.0] * 9, [(60, 50), (60, 90)], [])[0]
    assert "too few" in stability.verdict([10.0], STEADY, [])[0]


def test_it_sees_a_changed_picture_text_and_size():
    grey = np.full((8, 8, 4), 128, dtype="int16")
    assert stability.differs(("picture", [grey]), ("picture", [grey]), exact=True) == ""
    assert stability.differs(("picture", [grey + 1]), ("picture", [grey]), exact=True)
    assert stability.differs(("picture", [grey + 1]), ("picture", [grey]), exact=False) == ""
    assert "looks different" in stability.differs(("picture", [grey + 90]), ("picture", [grey]), exact=False)
    assert stability.differs(("picture", [grey[:4]]), ("picture", [grey]), exact=False)
    assert stability.differs(("text", "a"), ("text", "b"), exact=False)
    assert stability.differs(("size", 100), ("size", 150), exact=False)
