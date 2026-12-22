#!/usr/bin/env python3
"""Write src/wemute/assets/whats_new.json from the "### Highlights" / 「### 亮点」 parts of
CHANGELOG.md and CHANGELOG.zh.md (see wemute.whats_new). --check fails if it is out of date."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wemute.whats_new import ASSET, entries_from_changelogs, to_json  # noqa: E402


def main() -> int:
    text = to_json(
        entries_from_changelogs(
            (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"),
            (ROOT / "CHANGELOG.zh.md").read_text(encoding="utf-8"),
        )
    )
    if "--check" in sys.argv[1:]:
        current = ASSET.read_text(encoding="utf-8") if ASSET.exists() else ""
        if current != text:
            print(f"{ASSET.relative_to(ROOT)} is out of date: run scripts/whats-new.py", file=sys.stderr)
            return 1
        return 0
    ASSET.write_text(text, encoding="utf-8")
    print(f"wrote {ASSET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
