#!/usr/bin/env python3
"""Take the pictures of the documentation. It needs Playwright, Chrome and ffmpeg.

    python tools/pictures/shoot.py            everything
    python tools/pictures/shoot.py report     some: icon, report, demo, how, notes, social

Every text about a command comes out of the checker. Nothing is written by hand.
"""
import concurrent.futures
import json
import pathlib
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / "docs" / "img"
sys.path[:0] = [str(HERE), str(ROOT / "plugin" / "scripts")]

import notebook  # noqa: E402
import words  # noqa: E402
from misfirelib import report as reporting  # noqa: E402
from misfirelib.checks import Checker  # noqa: E402
from misfirelib.notebook import Notebook  # noqa: E402

SHOWN = ["nmap -sCV", "--sessions", "bloodhound-python -c All", "-bloodhound", "certsync", "hashcat -m 13100", "/cert-ignore", "remove object"]
FOOT = ("{n} commands checked in {t} seconds. Nothing was run.", "{n} comandos comprobados en {t} segundos. No se ha ejecutado ninguno.")


def new_page(browser, width, height, scheme="light", scale=1.5):
    return browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme, device_scale_factor=scale).new_page()


def open_notebook(folder, lang):
    path = pathlib.Path(folder) / lang
    path.mkdir()
    return Notebook.open(None, str(notebook.build(path, lang)))


def icon(browser, _):
    page = new_page(browser, 512, 512)
    page.set_content(f"<style>*{{margin:0}}svg{{display:block;width:512px;height:512px}}</style>{(OUT / 'icon.svg').read_text(encoding='utf-8')}")
    page.screenshot(path=str(ROOT / "plugin" / ".claude-plugin" / "icon.png"), omit_background=True)


def report(browser, books):
    for lang, nb in books.items():
        target = pathlib.Path(nb.root) / "report.html"
        reporting.write(nb, str(target), lang)
        for scheme in ("light", "dark"):
            page = new_page(browser, 1180, 836, scheme)
            page.goto(target.as_uri())
            page.screenshot(path=str(OUT / f"report-{lang}-{scheme}.png"))
            if scheme == "light":
                for part in ("gates", "findings"):
                    box = page.locator("section", has=page.locator("#" + part)).bounding_box()
                    page.screenshot(path=str(OUT / f"{part}-{lang}.png"), full_page=True,
                                    clip={"x": box["x"] - 28, "y": box["y"] - 24, "width": box["width"] + 56, "height": box["height"] + 48})


def demo_data(nb, lang):
    import time
    began = time.perf_counter()
    data = reporting.collect(Notebook(nb.root, nb.name), lang)
    took = time.perf_counter() - began
    checker = Checker(nb)
    found = {}
    for f in checker.run():
        found.setdefault(f.line, f)
    items = []
    for part in SHOWN:
        line, kind, text = next(m for module in data["modules"] for m in module["marks"] if part in m[2])
        f = found.get(line) if kind in ("broken", "none") else None
        bad = "remove object" if part == "remove object" else part if kind == "broken" else ""
        items.append({"line": line, "kind": kind, "text": text, "why": f.message(lang) if f else "", "bad": bad})
    seconds = f"{took:.1f}".replace(".", "," if lang == "es" else ".")
    return {"file": data["course"], "headline": data["headline"], "items": items, "foot": FOOT[lang == "es"].format(n=sum(data["totals"].values()), t=seconds),
            "modules": [{k: m[k] for k in ("number", "title", "state", "stateName", "marks")} for m in data["modules"] if m["marks"]]}


def demo(browser, books):
    for lang, nb in books.items():
        page = new_page(browser, 1120, 630, "dark", 1)
        page.goto((HERE / "demo.html").as_uri())
        total = page.evaluate("d => load(d)", demo_data(nb, lang))
        with tempfile.TemporaryDirectory() as frames:
            rate = 15
            for i in range(int(total * rate)):
                page.evaluate("t => seek(t)", i / rate)
                page.screenshot(path=f"{frames}/{i:04d}.png")
            palette = "split[a][b];[a]palettegen=max_colors=96:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(rate), "-i", f"{frames}/%04d.png", "-vf", palette, "-loop", "0", str(OUT / f"demo-{lang}.gif")], check=True)


def panel(browser, name, data, target, size, schemes=("light", "dark")):
    for scheme in schemes:
        page = new_page(browser, *size, scheme)
        page.goto((HERE / f"{name}.html").as_uri())
        page.evaluate("d => load(d)", data)
        page.evaluate("document.fonts.ready")
        page.screenshot(path=str(OUT / (f"{target}-{scheme}.png" if len(schemes) > 1 else f"{target}.png")), full_page=name != "social")


def how(browser, _):
    for lang, steps in words.HOW.items():
        panel(browser, "how", steps, f"how-{lang}", (1180, 200))


def notes(browser, _):
    for lang, data in words.NOTES.items():
        panel(browser, "notes", data, f"notes-{lang}", (1180, 200))


def social(browser, _):
    panel(browser, "social", {"text": words.SOCIAL, "marks": words.MARKS}, "social", (1280, 640), ("dark",))


STEPS = {f.__name__: f for f in (icon, report, demo, how, notes, social)}


def main():
    wanted = [a for a in sys.argv[1:] if not a.startswith("-")] or list(STEPS)
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
        books = {}
        if {"report", "demo"} & set(wanted):
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                books = dict(zip(("en", "es"), pool.map(lambda lang: open_notebook(folder, lang), ("en", "es"))))
        browser = p.chromium.launch(channel="chrome", headless=True)
        for name in wanted:
            STEPS[name](browser, books)
            print("done:", name)
        browser.close()


if __name__ == "__main__":
    main()
