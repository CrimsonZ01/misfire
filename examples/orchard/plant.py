#!/usr/bin/env python3
"""Make planted/ from clean/ and planted.json: the same notes with 20 mistakes on purpose.

    python examples/orchard/plant.py          write planted/
    python examples/orchard/plant.py --check  only say whether it is up to date
"""
import json
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent


def planted_text():
    text = (HERE / "clean" / "orchard.md").read_text(encoding="utf-8")
    for mistake in json.loads((HERE / "planted.json").read_text(encoding="utf-8")):
        for old, new in ([[mistake["old"], mistake["new"]]] if "old" in mistake else []) + mistake.get("also", []):
            if text.count(old) != 1:
                sys.exit(f"mistake {mistake['id']}: its text appears {text.count(old)} times in the clean notes")
            text = text.replace(old, new)
    return text


def main():
    target = HERE / "planted"
    text = planted_text()
    if "--check" in sys.argv:
        same = (target / "orchard.md").read_text(encoding="utf-8") == text
        print("planted/ is up to date" if same else "planted/ is out of date: run plant.py")
        return 0 if same else 1
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(HERE / "clean", target, ignore=shutil.ignore_patterns("backups", "review", "report.html", "state.json", "accepted.json", "evidence.json"))
    (target / "orchard.md").write_bytes(text.encode("utf-8"))
    print("planted/ written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
