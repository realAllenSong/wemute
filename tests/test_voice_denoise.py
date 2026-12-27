"""Voice denoise (MossFormer2_SE_48K on onnxruntime): DSP, worker, registration."""
from __future__ import annotations

import numpy as np
import pytest

from wemute.engines import voice_denoise as vd


class OnesMask:
    """Stands in for the ONNX session: a mask of ones keeps the spectrum unchanged."""

    def __init__(self):
        self.calls = []

    def run(self, _names, feeds):
        fb = feeds["fbank"]
        self.calls.append(fb.shape)
        return [np.ones((1, fb.shape[1], vd.NFFT // 2 + 1), np.float32)]


def test_unit_mask_gives_back_the_input_one_pass_and_windowed():
    rng = np.random.default_rng(1)
    for seconds in (0.5, 3.0, 25.0):                       # 25 s goes through the 4 s windows
        x = (rng.standard_normal(int(seconds * vd.SR)) * 0.1).astype(np.float32)
        y = vd.enhance(OnesMask(), x)
        assert y.shape == x.shape
        inner = slice(vd.WIN, len(x) - 2 * vd.WIN)        # the last partial frame is not covered
        assert np.max(np.abs(y[inner] - x[inner])) < 1e-4


def test_features_have_the_shape_the_network_expects():
    x = np.random.default_rng(0).standard_normal(vd.SR * 2) * 3000
    f = vd.features(x)
    assert f.shape == (1, 1 + (len(x) - vd.WIN) // vd.HOP, 180) and np.isfinite(f).all()


def test_deltas_of_a_ramp_are_its_slope_away_from_the_edges():
    ramp = np.arange(20, dtype=np.float32)[:, None] * np.ones((1, 3), np.float32)
    d = vd.deltas(ramp)
    assert np.allclose(d[2:-2], 1.0)


def test_dither_is_seeded():
    x = np.zeros(vd.SR)                                     # silence: dither decides the features
    assert np.array_equal(vd.fbank(x), vd.fbank(x))


def test_worker_cleans_identical_stereo_once(monkeypatch, tmp_path):
    import sys
    import types

    from wemute import ai_worker

    mono = (np.random.default_rng(2).standard_normal(vd.SR) * 0.1).astype(np.float32)
    fake_io = types.ModuleType("mlx_audio_io")
    fake_io.load = lambda path, sr, dtype: (np.stack([mono, mono], 1), sr)
    monkeypatch.setitem(sys.modules, "mlx_audio_io", fake_io)
    session = OnesMask()
    monkeypatch.setattr(ai_worker, "_prepare_session", lambda *a, **k: session)
    saved = {}
    monkeypatch.setattr(ai_worker, "_save_audio_stem", lambda audio, dest, rate: saved.update(a=audio, rate=rate))
    model = tmp_path / "m.onnx"
    model.write_bytes(b"x")
    ai_worker.denoise_voice(tmp_path / "in.wav", tmp_path / "out.wav", model, "onnxruntime-mossformer2-se",
                            ai_worker.InferenceSessionCache(), lambda *a, **k: None)
    assert len(session.calls) == 1                          # one channel's worth of work
    assert saved["a"].shape == (2, vd.SR) and saved["rate"] == vd.SR
    assert np.array_equal(saved["a"][0], saved["a"][1])


def test_the_action_and_its_package_are_registered():
    from wemute.capabilities import ACTIONS
    from wemute.domain import MediaKind, OperationKind
    from wemute.model_packages import load_manifests

    action = ACTIONS[OperationKind.DENOISE_VOICE]
    assert action.kind == MediaKind.AUDIO and action.package_ids == ("mossformer2-se-48k",)
    manifest = next(m for m in load_manifests() if m.id == "mossformer2-se-48k")
    manifest.validate()
    assert manifest.backend == "onnxruntime-mossformer2-se" and manifest.license == "Apache-2.0"


@pytest.mark.parametrize("seconds", [0.01])
def test_too_short_input_is_padded_not_rejected(seconds):
    x = np.zeros(int(seconds * vd.SR), np.float32)
    assert vd.enhance(OnesMask(), x).shape == x.shape
