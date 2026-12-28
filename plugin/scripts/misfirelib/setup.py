"""Create a notebook: its settings and, if there are no notes yet, the notes file with a legend."""
import os
import re

from .document import Document
from .helpdb import read_json
from .notebook import DEFAULTS, FOLDER, MisfireError, Notebook, write_json

HEAD = {
    "en": ("Placeholder legend", ["Placeholder", "What it is", "Format", "Made-up example", "Do not confuse with"],
           "Every placeholder goes between angle brackets, like `<DOMAIN>`; the brackets go away when you fill it in. A name means the same thing, in the same format, "
           "everywhere in these notes.\n> These tables define the ones shared by several modules. The ones used by a single module are defined at the top of that module.\n"
           "> The examples are invented and consistent with each other. Their addresses come from the ranges reserved for documentation."),
    "es": ("Leyenda de placeholders", ["Placeholder", "Qué es", "Formato", "Ejemplo ficticio", "No confundir con"],
           "Cada placeholder va entre ángulos, como `<DOMAIN>`; al rellenarlo se quitan también los ángulos. Un nombre significa lo mismo y tiene el mismo formato en todo el documento.\n"
           "> Estas tablas definen los que se usan en varios módulos. Los exclusivos de un módulo se definen al principio de ese módulo.\n"
           "> Los ejemplos son inventados y coherentes entre sí; las IP son de los rangos reservados para documentación."),
}


def legend(lang):
    title, columns, intro = HEAD[lang]
    rows = [f"## {title}", "", "> " + intro, ""]
    for group in read_json("legend.json"):
        rows += [f"### {group[lang]}", "", "| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
        for name, meaning, fmt, example, other in group["rows"]:
            pick = lambda v: v[lang] if isinstance(v, dict) else v
            others = ", ".join(f"`<{o}>`" for o in other) or "—"
            rows.append(f"| `<{name}>` | {pick(meaning)} | {pick(fmt)} | `{example}` | {others} |")
        rows.append("")
    return "\n".join(rows)


def create(root, name, document, source, modules, language, course="", bom=None, newline=None):
    """Returns (notebook, created the notes file)."""
    root = os.path.abspath(root)
    lang = "es" if language.lower().startswith("es") else "en"
    name = name or re.sub(r"[^a-z0-9]+", "-", os.path.splitext(os.path.basename(document))[0].lower()).strip("-")
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", name):
        raise MisfireError(f"The name of a notebook uses lowercase letters, digits and hyphens: {name!r} does not.")
    if os.path.exists(os.path.join(root, FOLDER, name, "config.json")):
        raise MisfireError(f"There is already a notebook called {name} here. Its settings are in {FOLDER}/{name}/config.json.")
    path = os.path.normpath(os.path.join(root, document))
    config = {k: DEFAULTS[k] for k in DEFAULTS}
    config = {**config, "name": name, "document": stored(document, root), "language": language, "modules": modules, "course": course,
              "source": {**DEFAULTS["source"], "root": stored(source, root) if source else ""}, "format": dict(DEFAULTS["format"])}
    if source and not os.path.isdir(os.path.join(root, source)):
        raise MisfireError(f"The folder with the material does not exist: {source}")
    new = not os.path.exists(path)
    if new:
        config["format"].update(bom=bool(bom), newline=newline or "lf")
        title = course or name
        text = f"# {title}\n\n{legend(lang)}"
        data = text.replace("\n", "\r\n" if config["format"]["newline"] == "crlf" else "\n").encode("utf-8")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write((b"\xef\xbb\xbf" if config["format"]["bom"] else b"") + data)
    else:
        doc = Document.load(path)
        config["format"].update(bom=doc.bom if bom is None else bom, newline=newline or ("crlf" if doc.crlf > doc.lf else "lf"))
        if not modules and doc.modules:
            config["modules"] = max(m.total for m in doc.modules)
    write_json(os.path.join(root, FOLDER, name, "config.json"), config)
    ignore = os.path.join(root, FOLDER, ".gitignore")
    if not os.path.exists(ignore):                          # words.json holds the names of your labs
        with open(ignore, "w", encoding="utf-8", newline="\n") as f:
            f.write("# Backups, lab names and course coverage are private: nothing in this folder goes to git.\n*\n")
    return Notebook(root, name), new


def stored(path, root):
    """How a path is written in the settings: relative if it was given like that, so the folder can be moved."""
    if os.path.isabs(path):
        inside = os.path.normcase(os.path.abspath(path)).startswith(os.path.normcase(root) + os.sep)
        path = os.path.relpath(path, root) if inside else path
    return os.path.normpath(path).replace("\\", "/")
