#!/usr/bin/env python3
"""How often does the checker complain about commands that are right?

It takes the examples of tldr-pages, written and reviewed by other people, for every tool that
Misfire knows, and checks them. Nothing is saved: the pages are read with `gh api` and forgotten.

    python tools/false_alarms.py            the summary and every complaint
"""
import concurrent.futures
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugin" / "scripts"))
sys.dont_write_bytecode = True

from misfirelib import shell  # noqa: E402
from misfirelib.helpdb import HelpDB  # noqa: E402

REPO = "repos/tldr-pages/tldr"


def gh(path, *more):
    return subprocess.run(["gh", "api", path, *more], capture_output=True, text=True, encoding="utf-8").stdout


def variants(command):
    """{{[-u|--user]}} is one option with two names; any other {{...}} is a value."""
    names = re.findall(r"\{\{\[([^\]{}]+)\]\}\}", command)
    for pick in ((0, -1) if names else (0,)):
        text = re.sub(r"\{\{\[([^\]{}]+)\]\}\}", lambda m: m.group(1).split("|")[pick], command)
        yield re.sub(r"\{\{([^{}]*)\}\}", lambda m: re.sub(r"[|\s].*", "", m.group(1).replace("path/to/", "")) or "value", text)


def main():
    db = HelpDB()
    tools = set(db.tools)
    tree = json.loads(gh(f"{REPO}/git/trees/main?recursive=1"))["tree"]
    pages = [t["path"] for t in tree if re.match(r"pages/(common|linux|windows)/[^/]+\.md$", t["path"])]
    wanted = [p for p in pages if any(p.split("/")[-1][:-3] == t.lower() or p.split("/")[-1].startswith(t.lower() + "-") for t in tools)]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        texts = list(pool.map(lambda p: gh(f"{REPO}/contents/{p}", "-H", "Accept: application/vnd.github.raw"), wanted))
    checked, complaints, used = 0, [], set()
    for path, text in zip(wanted, texts):
        lang = "powershell" if "/windows/" in path else "bash"
        for example in re.findall(r"^`(.+)`$", text, re.M):
            for command in dict.fromkeys(variants(example)):
                for c in shell.parse(command, lang, 1):
                    answer = db.check(c)
                    if answer.status not in ("ok", "problem"):
                        continue
                    checked += 1
                    used.add(path)
                    complaints += [(path, command, f"{p.kind} {p.what}") for p in answer.problems]
    print(f"{checked} commands of {len(used)} pages checked, {len({c for _, c, _ in complaints})} with a complaint")
    for path, command, problem in complaints:
        print(f"  {path.split('/')[-1]:28} {problem}  <-  {command}")


if __name__ == "__main__":
    main()
