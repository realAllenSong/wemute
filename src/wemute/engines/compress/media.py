"""Make videos and recordings smaller with FFmpeg, in formats every device plays.

Video comes out as H.264 MP4 in standard range (VideoToolbox on a Mac): the
one video format every phone, computer, browser and chat app plays. HEVC,
AV1, VP9, ProRes and HDR (iPhone HLG, PQ) are rewritten into it, HDR tone
mapped by VideoToolbox so it does not look grey on ordinary screens. An H.264
video that cannot get smaller is kept as it is.

- Without a target, a short sample is encoded at a few qualities and the
  lowest whose SSIM still reads as the original decides the whole video.
- With a target, the bitrate is what fits (target ÷ duration, less the
  sound); when that is too thin for the picture size, the picture steps down
  (1080p → 720p …) because a clean smaller picture beats a blocky large one.
  Hardware encoders drift, so the result is measured and re-encoded, scaled by
  the miss, until it fits.

Sound: lossless recordings (WAV, AIFF, ALAC, FLAC) become FLAC, still
lossless; with a target, AAC (HE-AAC when very small) at the rate that fits.
MP3 stays MP3; Opus, Vorbis, WMA, AMR and the like become AAC (.m4a).
"""

from __future__ import annotations

import json
import math
import platform
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from wemute.engines.common import ConversionError, last_line, run_tool
from wemute.engines.compress.result import Result
from wemute.paths import resolve_engine

TIMEOUT = 6 * 3600
LOSSLESS_AUDIO = {"pcm_s16le", "pcm_s16be", "pcm_s24le", "pcm_s24be", "pcm_s32le", "pcm_s32be",
                  "pcm_f32le", "pcm_f32be", "pcm_u8", "flac", "alac", "wavpack", "ape", "tta", "mlp", "truehd"}
# Containers, codecs and pixel formats every device plays.
VIDEO_CONTAINERS = {".mp4", ".mov", ".m4v"}
VIDEO_PIXELS = {"yuv420p", "yuvj420p"}
VIDEO_SOUND = {"aac", "mp3"}
SOUND_KEEP = {".mp3": {"mp3"}, ".m4a": {"aac"}, ".aac": {"aac"}, ".flac": {"flac"}}
# Lossy sound in another container, moved without re-encoding.
SOUND_COPY = {"aac": ".m4a", "mp3": ".mp3"}
HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}
SHORT_SIDES = (2160, 1440, 1080, 720, 540, 480, 360, 240)
# Bits per pixel per frame H.264 needs to look clean; below it, shrink the
# picture. Only the first guess: target mode measures the sizes around it.
BPP_GOOD = 0.07
BPP_FLOOR = 0.04
VIDEO_LOOKS_SAME = 0.985
AUTO_QUALITIES = (50, 55, 60, 65, 70, 75, 80)
SAMPLE_SECONDS = 8.0
# Target mode tries a few picture sizes on short samples at the real bitrate
# and keeps the one that looks closest to the original. Fixed rules of thumb
# fail both ways: screen recordings stay sharp at bitrates that would smear a
# sports clip, and need their resolution to keep text legible.
PROBE_SECONDS = 4.0
PROBE_POINTS = (0.3, 0.7)
# VideoToolbox puts a keyframe every half second unless told otherwise. One every
# ten seconds gave the same picture about 21% smaller (or far sharper at a fixed
# size) on a 1080p interview; players still seek instantly.
KEYFRAME_SECONDS = 10
# SSIM a smaller picture must gain before Wemute gives up the source resolution.
KEEP_SIZE_MARGIN = 0.0015


@dataclass
class Info:
    duration: float
    width: int = 0
    height: int = 0
    fps: float = 30.0
    video_codec: str = ""
    pixel_format: str = ""
    hdr: bool = False
    ten_bit: bool = False
    video_bitrate: int = 0
    audio_codec: str = ""
    audio_bitrate: int = 0
    channels: int = 2
    sample_rate: int = 48000
    has_audio: bool = False
    has_video: bool = False


def _tool(name: str) -> str:
    path = resolve_engine(name)
    if not path:
        raise ConversionError("FFmpeg is not available")
    return str(path)


@lru_cache(maxsize=1)
def _encoders() -> frozenset[str]:
    try:
        result = subprocess.run([_tool("ffmpeg"), "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return frozenset()
    names = set()
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 6:
            names.add(parts[1])
    return frozenset(names)


def probe(source: Path) -> Info:
    result = subprocess.run(
        [_tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(source)],
        capture_output=True, text=True, timeout=120,
    )
    if result.returncode != 0:
        raise ConversionError(last_line(result.stderr) or "Could not read this file")
    data = json.loads(result.stdout or "{}")
    fmt = data.get("format", {})
    info = Info(duration=float(fmt.get("duration") or 0))
    for stream in data.get("streams", []):
        kind = stream.get("codec_type")
        disposition = stream.get("disposition", {})
        if kind == "video" and not info.has_video and not disposition.get("attached_pic"):
            info.has_video = True
            info.width, info.height = int(stream.get("width") or 0), int(stream.get("height") or 0)
            rotation = 0
            for side in stream.get("side_data_list", []) or []:
                rotation = int(side.get("rotation", 0) or 0) or rotation
            if abs(rotation) in (90, 270):
                info.width, info.height = info.height, info.width
            rate = stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "30/1"
            try:
                top, bottom = rate.split("/")
                info.fps = float(top) / float(bottom) if float(bottom) else 30.0
            except ValueError:
                info.fps = 30.0
            if not math.isfinite(info.fps) or info.fps <= 0 or info.fps > 240:
                info.fps = 30.0
            info.video_codec = stream.get("codec_name", "")
            info.pixel_format = stream.get("pix_fmt") or ""
            info.hdr = (stream.get("color_transfer") or "") in HDR_TRANSFERS
            info.ten_bit = "10" in (stream.get("pix_fmt") or "") or "12" in (stream.get("pix_fmt") or "")
            info.video_bitrate = int(stream.get("bit_rate") or 0)
        elif kind == "audio" and not info.has_audio:
            info.has_audio = True
            info.audio_codec = stream.get("codec_name", "")
            info.audio_bitrate = int(stream.get("bit_rate") or 0)
            info.channels = int(stream.get("channels") or 2)
            info.sample_rate = int(stream.get("sample_rate") or 48000)
        if not info.duration and stream.get("duration"):
            info.duration = float(stream["duration"])
    if info.has_video and not info.video_bitrate and info.duration:
        total = int(fmt.get("bit_rate") or 0) or int(Path(source).stat().st_size * 8 / info.duration)
        info.video_bitrate = max(0, total - info.audio_bitrate)
    if info.has_audio and not info.audio_bitrate and info.duration and not info.has_video:
        info.audio_bitrate = int(fmt.get("bit_rate") or 0) or int(Path(source).stat().st_size * 8 / info.duration)
    return info


def plays_anywhere(source: Path, info: Info | None = None) -> bool:
    """Whether every phone, computer and browser plays ``source`` as it is."""
    info = info or probe(source)
    suffix = source.suffix.lower()
    if info.has_video:
        return (suffix in VIDEO_CONTAINERS and info.video_codec == "h264" and not info.hdr
                and info.pixel_format in VIDEO_PIXELS
                and (not info.has_audio or info.audio_codec in VIDEO_SOUND))
    if suffix == ".wav":
        return info.audio_codec.startswith("pcm_")
    return info.audio_codec in SOUND_KEEP.get(suffix, set())


def _ffmpeg(arguments: list[str], duration: float, progress: Callable[[float], None]) -> None:
    command = [_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *arguments]

    def on_line(line: str) -> None:
        key, _, value = line.partition("=")
        if key in {"out_time_us", "out_time_ms"} and duration > 0:
            progress(min(1.0, int(value) / (duration * 1_000_000)))

    result = run_tool(
        [*command[:-1], "-progress", "pipe:1", "-nostats", command[-1]],
        timeout=TIMEOUT, timeout_message="FFmpeg timed out", on_line=on_line,
    )
    if result.returncode != 0:
        lines = [line for line in result.stdout.splitlines() if "=" not in line]
        raise ConversionError(last_line("\n".join(lines)) or "FFmpeg could not compress this file")


# ── sound ─────────────────────────────────────────────────────────────────


def _aac(kbps: int, channels: int, sample_rate: int = 48000, *, native: bool = False) -> list[str]:
    """AAC at ``kbps``: Apple's encoder, within the limits it accepts.

    AudioToolbox refuses sample rates under 16 kHz with HE-AAC, most bitrates at
    8–11 kHz and low ones at 96 kHz, and HE-AAC above 40 kbps per channel, so the
    rate is resampled into its range and HE-AAC kept to where it works.
    ``native`` is FFmpeg's own encoder, the fallback when Apple's still refuses.
    """
    encoder = "aac" if native or "aac_at" not in _encoders() else "aac_at"
    arguments = ["-c:a", encoder, "-b:a", f"{kbps}k"]
    out_channels = 2 if kbps < 40 and channels > 2 else channels
    if encoder == "aac_at":
        arguments += ["-aac_at_mode", "cvbr"]
        if kbps < 64 and kbps / max(1, out_channels) <= 40:
            # AudioToolbox takes the numeric profile: 4 = HE-AAC, 28 = HE-AAC v2.
            arguments += ["-profile:a", "28" if kbps < 32 and out_channels == 2 else "4"]
    if sample_rate < 22050 or sample_rate > 48000:
        arguments += ["-ar", "44100" if sample_rate < 22050 or sample_rate % 11025 == 0 else "48000"]
    if out_channels != channels:
        arguments += ["-ac", str(out_channels)]
    return arguments


def _with_fallback(run: Callable[[bool], None]) -> None:
    """Run an encode; if Apple's AAC encoder refuses the sound, once more with FFmpeg's."""
    try:
        run(False)
    except ConversionError:
        if "aac_at" not in _encoders():
            raise
        run(True)


def _sound_budget(total_kbps: float, info: Info) -> int:
    # Sound takes at most about a sixth of a tight budget: HE-AAC at 48 kbps
    # still carries speech and music cleanly, the picture needs the rest.
    for floor, kbps in ((2500, 160), (1500, 128), (800, 96), (400, 64), (200, 48)):
        if total_kbps >= floor:
            return kbps
    return 32


def compress_audio(source: Path, target: int, work: Path, progress: Callable[[float], None]) -> Result:
    info = probe(source)
    original = source.stat().st_size
    suffix = source.suffix.lower()
    lossless_source = info.audio_codec in LOSSLESS_AUDIO
    if not info.has_audio or info.duration <= 0:
        raise ConversionError("No sound was found in this file")
    universal = plays_anywhere(source, info)
    converted = not universal
    if converted and 0 < target and original <= target:
        # Already small enough, only in the wrong format: as small as it sounds.
        target = 0

    def result(path: Path, lossless: bool, note: str = "", **values: object) -> Result:
        label = path.suffix[1:].upper()
        if converted and not note:
            note, values = "compress_universal", {"format": label}
        return Result(path, path.suffix, lossless=lossless, note=note, values=values, converted=converted)

    attempts: list[tuple[Path, str]] = []
    if lossless_source:
        flac = work / "sound.flac"
        _ffmpeg(["-i", str(source), "-map", "0:a:0", "-map_metadata", "0", "-c:a", "flac",
                 "-compression_level", "12", str(flac)], info.duration, lambda v: progress(0.4 * v))
        attempts.append((flac, "compress_flac" if suffix != ".flac" else ""))
    elif info.audio_codec in SOUND_COPY:
        # Same sound, minus embedded cover art and extra streams, in the
        # container that goes with it (AAC in a .mkv or .m4b becomes .m4a).
        stripped = work / f"sound{SOUND_COPY[info.audio_codec]}"
        try:
            _ffmpeg(["-i", str(source), "-map", "0:a:0", "-map_metadata", "0", "-c:a", "copy", str(stripped)],
                    info.duration, lambda v: progress(0.2 * v))
            attempts.append((stripped, ""))
        except ConversionError:
            pass
    fitting = [(path, note) for path, note in attempts
               if (path.stat().st_size < original or converted) and (target <= 0 or path.stat().st_size <= target)]
    if fitting:
        path, note = min(fitting, key=lambda item: item[0].stat().st_size)
        return result(path, True, note)
    if target <= 0:
        if universal:
            return Result(None, suffix, lossless=True)
        # Opus, Vorbis, WMA …: AAC in about the same space.
        target = int(original * 0.97)

    kbps = int(target * 8 * 0.97 / info.duration / 1000)
    source_kbps = (info.audio_bitrate or 0) // 1000
    if universal and not lossless_source and source_kbps and kbps >= source_kbps:
        return Result(None, suffix, lossless=True, missed=True)
    kbps = max(16, min(kbps, 256))
    if suffix == ".mp3" or info.audio_codec == "mp3":
        extension, codec = ".mp3", lambda rate: ["-c:a", "libmp3lame", "-b:a", f"{max(32, rate)}k"]
    else:
        extension, codec = ".m4a", lambda rate, native=False: _aac(rate, info.channels, info.sample_rate,
                                                                   native=native)
    smallest: Path | None = None
    for attempt in range(3):
        output = work / f"sound-{attempt}{extension}"
        arguments = ["-i", str(source), "-map", "0:a:0", "-map_metadata", "0", "-vn"]
        report = lambda v, a=attempt: progress(min(0.95, 0.4 + 0.2 * a + 0.2 * v))  # noqa: E731
        if extension == ".m4a":
            _with_fallback(lambda native, rate=kbps, out=output, report=report:
                           _ffmpeg([*arguments, *codec(rate, native), str(out)], info.duration, report))
        else:
            _ffmpeg([*arguments, *codec(kbps), str(output)], info.duration, report)
        size = output.stat().st_size
        if smallest is None or size < smallest.stat().st_size:
            smallest = output
        if size <= target:
            if converted:
                return result(output, False)
            note = "compress_as" if extension != suffix else ""
            return Result(output, extension, lossless=False, note=note, values={"format": extension[1:].upper()})
        kbps = max(16, int(kbps * target / size * 0.96))
    assert smallest is not None
    return Result(smallest, extension, lossless=False, missed=True, converted=converted)


# ── video ─────────────────────────────────────────────────────────────────


def _video_encoder() -> tuple[str, bool]:
    """(encoder, hardware): H.264, by VideoToolbox on a Mac, x264 elsewhere."""
    if platform.system() == "Darwin" and "h264_videotoolbox" in _encoders():
        return "h264_videotoolbox", True
    return "libx264", False


@lru_cache(maxsize=1)
def _can_tone_map() -> bool:
    """Whether VideoToolbox can bring HDR down to standard range here (macOS 13+)."""
    if platform.system() != "Darwin":
        return False
    try:
        # One grey 64×64 10-bit frame through a pipe (the bundled FFmpeg has no lavfi).
        frame = (512).to_bytes(2, "little") * (64 * 64 * 3 // 2)
        result = subprocess.run(
            [_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", *_HARDWARE,
             "-f", "rawvideo", "-pix_fmt", "yuv420p10le", "-s", "64x64", "-r", "1", "-i", "pipe:0",
             "-vf", _tone_map(None), "-frames:v", "1", "-f", "null", "-"],
            input=frame, capture_output=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError, ConversionError):
        return False
    return result.returncode == 0


_HARDWARE = ["-init_hw_device", "videotoolbox=vt", "-filter_hw_device", "vt"]


def _tone_map(size: tuple[int, int] | None) -> str:
    """HDR (HLG or PQ, 10-bit) to standard-range BT.709, as Apple's own apps do it."""
    scale = f"w={size[0]}:h={size[1]}:" if size else ""
    return (f"format=p010le,hwupload,scale_vt={scale}color_matrix=bt709:color_primaries=bt709:"
            "color_transfer=bt709,hwdownload,format=p010le,format=yuv420p")


def _input_arguments(info: Info) -> list[str]:
    """What goes before ``-i``: the VideoToolbox device when HDR is tone mapped."""
    return list(_HARDWARE) if info.hdr and _can_tone_map() else []


def _even(value: float) -> int:
    return max(2, int(round(value / 2)) * 2)


def _frame(info: Info, video_kbps: float) -> tuple[int, int, float]:
    """The largest picture (and frame rate) the bitrate can fill cleanly."""
    fps = info.fps
    short = min(info.width, info.height) or 720
    candidates = [side for side in SHORT_SIDES if side <= short] or [short]
    if short not in candidates:
        candidates.insert(0, short)

    def size_for(side: int) -> tuple[int, int]:
        ratio = side / short
        return _even(info.width * ratio), _even(info.height * ratio)

    for allow_fps_cut in (False, True):
        rate = min(fps, 30.0) if allow_fps_cut else fps
        for side in candidates:
            width, height = size_for(side)
            if video_kbps * 1000 / (width * height * rate) >= BPP_GOOD:
                return width, height, rate
    # Too thin for any clean picture: the smallest the budget can still carry.
    rate = min(fps, 30.0)
    for side in reversed(candidates):
        width, height = size_for(side)
        if video_kbps * 1000 / (width * height * rate) >= BPP_FLOOR or side == candidates[-1]:
            return width, height, rate
    width, height = size_for(candidates[-1])
    return width, height, rate


def _video_arguments(info: Info, encoder: str, *, kbps: float | None = None, quality: int | None = None,
                     size: tuple[int, int] | None = None, fps: float | None = None) -> list[str]:
    """H.264, 8-bit 4:2:0, High profile, standard range: what every device decodes."""
    arguments = ["-map", "0:v:0", "-c:v", encoder,
                 "-g", str(max(1, round((fps or info.fps or 25) * KEYFRAME_SECONDS))),
                 "-tag:v", "avc1", "-profile:v", "high"]
    if encoder == "h264_videotoolbox":
        arguments += ["-allow_sw", "1"]
        if quality is not None:
            arguments += ["-q:v", str(quality)]
        else:
            arguments += ["-b:v", f"{int(kbps)}k", "-maxrate", f"{int(kbps * 1.5)}k", "-bufsize", f"{int(kbps * 2)}k"]
    else:
        arguments += ["-preset", "medium"]
        if quality is not None:
            arguments += ["-crf", str(quality)]
        else:
            arguments += ["-b:v", f"{int(kbps)}k", "-maxrate", f"{int(kbps * 1.5)}k", "-bufsize", f"{int(kbps * 2)}k"]
    filters = []
    resized = bool(size) and (size[0], size[1]) != (info.width, info.height)
    if info.hdr and _can_tone_map():
        filters.append(_tone_map(size if resized else None))
        arguments += ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    elif resized:
        filters.append(f"scale={size[0]}:{size[1]}:flags=lanczos")
    if fps and fps < info.fps - 0.5:
        filters.append(f"fps={fps:g}")
    filters.append("format=yuv420p")
    arguments += ["-vf", ",".join(filters)]
    return arguments


def _audio_arguments(info: Info, kbps: int | None, native: bool = False) -> list[str]:
    if not info.has_audio:
        return []
    arguments = ["-map", "0:a:0"]
    source_kbps = info.audio_bitrate // 1000
    if info.audio_codec == "aac" and (kbps is None or (source_kbps and source_kbps <= kbps)):
        return arguments + ["-c:a", "copy"]
    return arguments + _aac(kbps or 160, info.channels, info.sample_rate, native=native)


def _ssim(reference: Path, candidate: Path, size: tuple[int, int]) -> float:
    command = [
        _tool("ffmpeg"), "-hide_banner", "-nostdin", "-i", str(candidate), "-i", str(reference),
        "-lavfi", f"[0:v]scale={size[0]}:{size[1]}:flags=bicubic,setsar=1[a];[1:v]scale={size[0]}:{size[1]}:flags=bicubic,setsar=1[b];[a][b]ssim",
        "-f", "null", "-",
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=600)
    for line in reversed(result.stderr.splitlines()):
        if "All:" in line:
            try:
                return float(line.split("All:")[1].split()[0])
            except (IndexError, ValueError):
                return 0.0
    return 0.0


def _cut(source: Path, info: Info, work: Path, at: float, seconds: float, name: str) -> Path | None:
    """A lossless piece of the picture, ``seconds`` long around ``at`` (0–1) of the way in.

    HDR is tone mapped here already, so samples are compared with what the
    result should look like (see :func:`_sample_info`).
    """
    span = min(seconds, info.duration or seconds)
    start = max(0.0, min(info.duration - span, info.duration * at - span / 2)) if info.duration > span * 1.5 else 0.0
    sample = work / f"{name}.mkv"
    picture = ["-vf", _tone_map(None)] if info.hdr and _can_tone_map() else []
    subprocess.run(
        [_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *_input_arguments(info),
         "-ss", f"{start:.2f}", "-i", str(source), "-t", f"{span:.2f}", "-map", "0:v:0", *picture,
         "-c:v", "ffv1", "-an", str(sample)],
        capture_output=True, timeout=600,
    )
    return sample if sample.exists() and sample.stat().st_size > 0 else None


def _sample_info(info: Info) -> Info:
    """The source as its samples are: already standard range, 8-bit."""
    return replace(info, hdr=False, ten_bit=False) if info.hdr and _can_tone_map() else info


def _sizes(info: Info) -> list[tuple[int, int]]:
    """The source size and the usual steps below it, largest first."""
    short = min(info.width, info.height)
    sides = [short, *(side for side in SHORT_SIDES if side < short)]
    return [(_even(info.width * side / short), _even(info.height * side / short)) for side in sides]


def _best_frame(source: Path, info: Info, encoder: str, video_kbps: float, work: Path,
                progress: Callable[[float], None]) -> tuple[int, int, float]:
    """The picture size that looks best at ``video_kbps``, measured on samples."""
    width, height, fps = _frame(info, video_kbps)
    sizes = _sizes(info)
    guess = sizes.index((width, height)) if (width, height) in sizes else len(sizes) - 1
    # Every size from the source's own down to one below the rule of thumb's pick:
    # with sparse keyframes the full picture often holds up at budgets the rule
    # of thumb would shrink, and the probes are cheap.
    candidates = sizes[: guess + 2]
    if len(candidates) <= 1:
        return width, height, fps
    samples = [cut for index, at in enumerate(PROBE_POINTS)
               if (cut := _cut(source, info, work, at, PROBE_SECONDS, f"probe-{index}")) is not None]
    if not samples:
        return width, height, fps
    # Compare at most at 1080p; finer detail than that does not change the ranking.
    scale = min(1.0, 1080 / min(info.width, info.height))
    compare = (_even(info.width * scale), _even(info.height * scale))
    best, best_score = (width, height), -1.0
    steps = len(candidates) * len(samples)
    for index, size in enumerate(candidates):
        scores = []
        for number, sample in enumerate(samples):
            encoded = work / f"probe-{index}-{number}.mp4"
            subprocess.run(
                [_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", str(sample),
                 *_video_arguments(_sample_info(info), encoder, kbps=video_kbps, size=size, fps=fps),
                 "-an", str(encoded)],
                capture_output=True, timeout=600,
            )
            scores.append(_ssim(sample, encoded, compare) if encoded.exists() else 0.0)
            progress(0.25 * (index * len(samples) + number + 1) / steps)
        score = sum(scores) / len(scores)
        # Largest first: a smaller picture has to look clearly better to win,
        # so a tie keeps the resolution the person shot.
        if best_score < 0 or score > best_score + KEEP_SIZE_MARGIN:
            best, best_score = size, score
    return best[0], best[1], fps


def _looks_same_quality(source: Path, info: Info, encoder: str, work: Path) -> int:
    """The lowest quality whose sample still looks like the original."""
    sample = _cut(source, info, work, 0.4, SAMPLE_SECONDS, "sample")
    if sample is None:
        return AUTO_QUALITIES[-1] if encoder == "h264_videotoolbox" else 20
    qualities = AUTO_QUALITIES if encoder == "h264_videotoolbox" else (28, 26, 24, 22, 20, 18)
    chosen = qualities[-1]
    for quality in qualities:
        encoded = work / f"sample-{quality}.mp4"
        subprocess.run(
            [_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", str(sample),
             *_video_arguments(_sample_info(info), encoder, quality=quality), "-an", str(encoded)],
            capture_output=True, timeout=600,
        )
        if encoded.exists() and _ssim(sample, encoded, (info.width, info.height)) >= VIDEO_LOOKS_SAME:
            chosen = quality
            break
    return chosen


def compress_video(source: Path, target: int, work: Path, progress: Callable[[float], None]) -> Result:
    info = probe(source)
    if not info.has_video:
        return compress_audio(source, target, work, progress)
    if info.duration <= 0 or not info.width:
        raise ConversionError("Could not read this video")
    original = source.stat().st_size
    suffix = source.suffix.lower()
    universal = plays_anywhere(source, info)
    converted = not universal
    extension = suffix if universal else ".mp4"
    encoder, _hardware = _video_encoder()
    common = ["-map_metadata", "0", "-movflags", "+faststart"]

    def encode(output: Path, video: list[str], audio_kbps: int | None, report: Callable[[float], None]) -> int:
        _with_fallback(lambda native: _ffmpeg(
            [*_input_arguments(info), "-i", str(source), *video, *_audio_arguments(info, audio_kbps, native),
             *common, str(output)], info.duration, report))
        return output.stat().st_size

    def made(path: Path, size: tuple[int, int] | None = None, missed: bool = False) -> Result:
        height = min(size) if size and size != (info.width, info.height) else 0
        if converted:
            note = "compress_universal_scaled" if height else "compress_universal"
            values: dict[str, object] = {"format": "H.264 MP4", "size": f"{height}p"}
        else:
            note = "compress_video_scaled" if height else ""
            values = {"height": height}
        return Result(path, path.suffix, lossless=False, missed=missed, note=note, values=values,
                      converted=converted)

    if 0 < target and original <= target:
        # Already small enough, only in a format some devices cannot play.
        target = 0
    # No target: the lowest quality that still looks the same.
    if target <= 0:
        progress(0.02)
        quality = _looks_same_quality(source, info, encoder, work)
        output = work / f"video{extension}"
        size = encode(output, _video_arguments(info, encoder, quality=quality), None,
                      lambda v: progress(0.1 + 0.88 * v))
        if universal:
            return made(output) if size < original * 0.95 else Result(None, suffix, lossless=True)
        if size < original:
            return made(output)
        # H.264 needs more room than HEVC or AV1 for the same picture: the
        # best-looking copy that still fits in the original's size.
        target = int(original * 0.97)

    total_kbps = target * 8 * 0.96 / info.duration / 1000
    audio_kbps = _sound_budget(total_kbps, info) if info.has_audio else 0
    if info.has_audio and info.audio_codec == "aac" and info.audio_bitrate and info.audio_bitrate // 1000 <= audio_kbps:
        audio_kbps = info.audio_bitrate // 1000
    video_kbps = max(30.0, total_kbps - audio_kbps)
    if universal and info.video_bitrate and video_kbps * 1000 >= info.video_bitrate:
        # The picture already fits; re-encoding at the same size only trims the rest.
        width, height, fps = info.width, info.height, info.fps
        video_kbps = info.video_bitrate / 1000 * 0.98
    else:
        width, height, fps = _best_frame(source, info, encoder, video_kbps, work, progress)
    audio_bytes = audio_kbps * 1000 / 8 * info.duration
    best: Path | None = None
    smallest: Path | None = None
    for attempt in range(3):
        output = work / f"video-{attempt}{extension}"
        size = encode(output, _video_arguments(info, encoder, kbps=video_kbps, size=(width, height), fps=fps),
                      audio_kbps,
                      lambda v, a=attempt: progress(min(0.98, 0.25 + 0.73 * (a + v) / (a + 1.3))))
        if smallest is None or size < smallest.stat().st_size:
            smallest = output
        if size <= target and (best is None or size > best.stat().st_size):
            best = output
        if target * 0.9 <= size <= target:
            break
        # Hardware rate control drifts both ways: scale by the miss and try again.
        video_bytes = max(1.0, size - audio_bytes)
        video_kbps = max(20.0, video_kbps * (target * 0.96 - audio_bytes) / video_bytes)
    if best is not None:
        return made(best, (width, height))
    assert smallest is not None
    if universal and smallest.stat().st_size >= original:
        return Result(None, suffix, lossless=True, missed=True)
    return made(smallest, (width, height), missed=True)
