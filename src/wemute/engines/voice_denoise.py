"""Voice denoise: MossFormer2_SE_48K (ClearerVoice-Studio) on onnxruntime, without PyTorch.

The network is the ClearerVoice-Studio MossFormer2_SE_48K checkpoint (Apache-2.0, Alibaba
Speech Lab), exported to ONNX with dynamic length. The feature and synthesis steps below
re-implement ClearerVoice's decode_one_audio_mossformer2_se_48k in numpy and were checked
against it on 11 real noisy recordings (same STOI 0.875/0.874, PESQ 2.40/2.40, DNSMOS
3.00/3.00; outputs agree to 24-64 dB, as close as ClearerVoice on CPU vs GPU).
"""
from __future__ import annotations

import numpy as np

SR, WIN, HOP, NFFT, NMELS = 48000, 1920, 384, 1920, 60
MAX_WAV = 32768.0
EPS = np.finfo(np.float32).eps


def hamming(n: int) -> np.ndarray:
    """torch.hamming_window(n, periodic=False)"""
    return (0.54 - 0.46 * np.cos(2 * np.pi * np.arange(n) / (n - 1))).astype(np.float64)


def frames(x: np.ndarray, size: int, shift: int) -> np.ndarray:
    n = 1 + (len(x) - size) // shift
    idx = np.arange(size)[None] + shift * np.arange(n)[:, None]
    return x[idx]


def mel_banks(num_bins: int, padded: int, sr: float, low: float = 20.0, high: float = 0.0) -> np.ndarray:
    mel = lambda f: 1127.0 * np.log(1.0 + f / 700.0)       # noqa: E731
    nyq = 0.5 * sr
    high = high + nyq if high <= 0 else high
    lo, hi = mel(low), mel(high)
    delta = (hi - lo) / (num_bins + 1)
    b = np.arange(num_bins)[:, None]
    left, center, right = lo + b * delta, lo + (b + 1) * delta, lo + (b + 2) * delta
    m = mel(sr / padded * np.arange(padded // 2))[None]
    up, down = (m - left) / (center - left), (right - m) / (right - center)
    banks = np.maximum(0.0, np.minimum(up, down))
    return np.pad(banks, ((0, 0), (0, 1)))                # Kaldi drops the Nyquist bin; torchaudio pads it


_BANKS = mel_banks(NMELS, 2048, SR)
_WIN = hamming(WIN)


def fbank(x: np.ndarray, dither: float = 1.0, seed: int = 0) -> np.ndarray:
    """x: float64 samples scaled like int16. Returns [frames, 60].

    ClearerVoice computes the fbank with dither=1.0 (Gaussian noise of std 1 on the int16
    scale, per frame). It matters: in near-silent frames it sets the log energy, and the
    network was trained on dithered features. Seeded so a file always gives the same result."""
    f = frames(x, WIN, HOP).astype(np.float64)
    if dither:
        f = f + np.random.default_rng(seed).standard_normal(f.shape) * dither
    f = f - f.mean(axis=1, keepdims=True)
    prev = np.concatenate([f[:, :1], f[:, :-1]], axis=1)
    f = (f - 0.97 * prev) * _WIN
    spec = np.abs(np.fft.rfft(f, n=2048, axis=1)) ** 2       # [frames, 1025]
    return np.log(np.maximum(spec @ _BANKS.T, EPS)).astype(np.float32)


def deltas(feat: np.ndarray, n: int = 2) -> np.ndarray:
    """torchaudio.functional.compute_deltas along time, win_length 5, replicate padding. feat: [T, D]."""
    pad = np.pad(feat, ((n, n), (0, 0)), mode="edge")
    T = feat.shape[0]
    num = sum(k * (pad[n + k:n + k + T] - pad[n - k:n - k + T]) for k in range(1, n + 1))
    return (num / (2 * sum(k * k for k in range(1, n + 1)))).astype(np.float32)


def features(x: np.ndarray) -> np.ndarray:
    fb = fbank(x)
    d1 = deltas(fb)
    return np.concatenate([fb, d1, deltas(d1)], axis=1)[None]     # [1, T, 180]


def stft(x: np.ndarray) -> np.ndarray:
    return np.fft.rfft(frames(x, WIN, HOP) * _WIN, n=NFFT, axis=1)    # [T, 961]


def istft(spec: np.ndarray, length: int) -> np.ndarray:
    """torch.istft(center=False, window=hamming(sym), length) for [T, F] complex."""
    T = spec.shape[0]
    fr = np.fft.irfft(spec, n=NFFT, axis=1)[:, :WIN] * _WIN
    n = WIN + HOP * (T - 1)
    y, env = np.zeros(n), np.zeros(n)
    for t in range(T):
        y[t * HOP:t * HOP + WIN] += fr[t]
        env[t * HOP:t * HOP + WIN] += _WIN ** 2
    y = np.where(env > 1e-11, y / np.maximum(env, 1e-11), 0.0)
    out = np.zeros(length)
    out[:min(length, n)] = y[:length]
    return out


def enhance_segment(session, x: np.ndarray) -> np.ndarray:
    """x: float64 int16-scaled samples (>= one window). Returns the same length."""
    mask = session.run(None, {"fbank": features(x)})[0]           # [1, T, 961]
    return istft(stft(x) * mask[0], len(x))


def enhance(session, audio: np.ndarray, one_pass_s: float = 20.0, window_s: float = 4.0,
            on_progress=None) -> np.ndarray:
    """audio: float in [-1, 1] at 48 kHz, mono. ClearerVoice's decoding: up to 20 s in one pass,
    longer inputs in 4 s windows with a 3 s stride (0.5 s trimmed at each inner edge)."""
    x = audio.astype(np.float64) * MAX_WAV
    n = len(x)
    if n <= SR * one_pass_s:
        if n < WIN:
            x = np.pad(x, (0, WIN - n))
        return (enhance_segment(session, x)[:n] / MAX_WAV).astype(np.float32)
    window = int(SR * window_s)
    stride = int(window * 0.75)
    t = n
    if t < window:
        x = np.concatenate([x, np.zeros(window - t)])
    elif t < window + stride:
        x = np.concatenate([x, np.zeros(window + stride - t)])
    elif (t - window) % stride != 0:
        x = np.concatenate([x, np.zeros(t - (t - window) // stride * stride)])
    t = len(x)
    out = np.zeros(t)
    give = (window - stride) // 2
    i = 0
    while i + window <= t:
        seg = enhance_segment(session, x[i:i + window])
        last = i + stride + window > t
        # Upstream drops 0.5 s at both ends of every window, including the end of the
        # last one, which left the final 0.5 s of some long files silent; the last
        # window here writes through to the end.
        if i == 0:
            out[:window if last else window - give] = seg if last else seg[:-give]
        else:
            out[i + give:i + window if last else i + window - give] = seg[give:] if last else seg[give:-give]
        i += stride
        if on_progress is not None:
            on_progress(min(1.0, i / t))
    return (out[:n] / MAX_WAV).astype(np.float32)
