"""「已更新到 X」: once, after Wemute is updated, a few plain lines of what is new.

The lines are the "### Highlights" (「### 亮点」) part of each release in CHANGELOG.md /
CHANGELOG.zh.md, carried in the app as ``assets/whats_new.json`` (``scripts/whats-new.py``
writes it, ``scripts/build-macos.sh`` runs it, and a test fails if it falls behind the
changelogs), so they show offline and in the app's language.

The rules follow ASMO (realAllenSong/ASMO, ASMO/Domain/WhatsNew.swift):

- a fresh install records the version quietly and shows nothing;
- someone updating from a version before this popup existed hears about this version only;
- same or older version: nothing, and the newer version stays the one seen;
- several versions skipped: their highlights together, newest first, at most six lines.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

ASSET = Path(__file__).resolve().parent / "assets" / "whats_new.json"

MAX_LINES = 6

CHANGELOG_URLS = {
    "en": "https://github.com/realAllenSong/wemute/blob/main/CHANGELOG.md",
    "zh": "https://github.com/realAllenSong/wemute/blob/main/CHANGELOG.zh.md",
}


@dataclass(frozen=True)
class Entry:
    """One release's highlights, in both languages."""

    version: str
    en: tuple[str, ...] = ()
    zh: tuple[str, ...] = ()

    def lines(self, chinese: bool) -> tuple[str, ...]:
        """In the app's language; the other one if this one has none."""
        own = self.zh if chinese else self.en
        return own or (self.en if chinese else self.zh)


@dataclass(frozen=True)
class Decision:
    """What to show now (newest first; empty: nothing) and the version to remember as seen."""

    entries: tuple[Entry, ...] = field(default_factory=tuple)
    record: str = ""


def _parts(version: str) -> list[int]:
    parts = []
    for piece in version.strip().lstrip("vV").split("."):
        digits = re.match(r"\d+", piece)
        parts.append(int(digits.group()) if digits else 0)
    return parts


def is_newer(a: str, b: str) -> bool:
    """"0.10" is newer than "0.9.2"; "0.9.0" is the same as "0.9"."""
    x, y = _parts(a), _parts(b)
    for index in range(max(len(x), len(y))):
        p = x[index] if index < len(x) else 0
        q = y[index] if index < len(y) else 0
        if p != q:
            return p > q
    return False


def same(a: str, b: str) -> bool:
    return not is_newer(a, b) and not is_newer(b, a)


def decide(last_seen: str | None, current: str, used_before: bool, entries: list[Entry] | tuple[Entry, ...]) -> Decision:
    """- last_seen: the version recorded last time ("" or None if never).
    - used_before: whether this Mac used Wemute before; a fresh install records quietly.
    """
    known = [entry for entry in entries if entry.en or entry.zh]
    if not last_seen:
        now = tuple(entry for entry in known if same(entry.version, current)) if used_before else ()
        return Decision(now, current)
    if not is_newer(current, last_seen):
        return Decision((), last_seen)
    between = [entry for entry in known if is_newer(entry.version, last_seen) and not is_newer(entry.version, current)]
    between.sort(key=lambda entry: _parts(entry.version), reverse=True)
    return Decision(tuple(between), current)


def lines(entries: list[Entry] | tuple[Entry, ...], chinese: bool, limit: int = MAX_LINES) -> list[str]:
    """The popup's lines: newest release first, at most ``limit``, no line twice."""
    out: list[str] = []
    for entry in entries:
        for line in entry.lines(chinese):
            if len(out) < limit and line not in out:
                out.append(line)
    return out


def latest_up_to(current: str, entries: list[Entry] | tuple[Entry, ...]) -> Entry | None:
    """For Settings: this version's highlights, or the latest earlier release that has some."""
    known = [entry for entry in entries if (entry.en or entry.zh) and not is_newer(entry.version, current)]
    known.sort(key=lambda entry: _parts(entry.version), reverse=True)
    return known[0] if known else None


# Reading the changelogs -----------------------------------------------------------------

_RELEASE = re.compile(r"^##\s+v?(\d+(?:\.\d+)*)\b")


def highlights(changelog: str) -> list[tuple[str, list[str]]]:
    """Under each "## v<version>", the bullets of its "### Highlights" / 「### 亮点」 part.

    A bullet may wrap onto indented lines. Releases without such a part are left out."""
    out: list[tuple[str, list[str]]] = []
    version: str | None = None
    in_highlights = False
    bullets: list[str] = []

    def flush() -> None:
        if version and bullets:
            out.append((version, list(bullets)))
        bullets.clear()

    for raw in changelog.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            flush()
            match = _RELEASE.match(line)
            version = match.group(1) if match else None
            in_highlights = False
        elif line.startswith("### "):
            name = line[4:].strip().lower()
            in_highlights = name in ("highlights", "亮点")
        elif in_highlights and line.startswith("- "):
            bullets.append(line[2:].strip())
        elif in_highlights and line and bullets and raw.startswith((" ", "\t")):
            bullets[-1] = f"{bullets[-1]} {line}"
    flush()
    return out


def entries_from_changelogs(english: str, chinese: str) -> list[Entry]:
    """Both changelogs' highlights as entries, newest first, as whats_new.json holds them."""
    en = highlights(english)
    zh = highlights(chinese)
    versions: list[str] = []
    for version, _ in en + zh:
        if not any(same(version, known) for known in versions):
            versions.append(version)
    versions.sort(key=_parts, reverse=True)

    def find(pairs: list[tuple[str, list[str]]], version: str) -> tuple[str, ...]:
        return next((tuple(found) for v, found in pairs if same(v, version)), ())

    return [Entry(version, find(en, version), find(zh, version)) for version in versions]


def to_json(entries: list[Entry]) -> str:
    payload = [{"version": entry.version, "en": list(entry.en), "zh": list(entry.zh)} for entry in entries]
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def load(path: Path = ASSET) -> list[Entry]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    entries = []
    if isinstance(payload, list):
        for item in payload:
            if not isinstance(item, dict) or not isinstance(item.get("version"), str):
                continue
            en = tuple(line for line in item.get("en") or () if isinstance(line, str) and line)
            zh = tuple(line for line in item.get("zh") or () if isinstance(line, str) and line)
            entries.append(Entry(item["version"], en, zh))
    return entries
