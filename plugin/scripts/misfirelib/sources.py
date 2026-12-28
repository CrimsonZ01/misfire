"""Read the course material of a module: sections, your writeups, the walkthrough and the cheatsheet.

Material is only read. What matters here is knowing which files there are, where your writeup
starts inside each section, and which of its commands were really run.
"""
import csv
import fnmatch
import os
import re

from . import shell
from .document import Document
from .notebook import MisfireError

WALKTHROUGH = re.compile(r"walk-?\s?through|soluci[oó]n|solutions?\b", re.I)
CHEATSHEET = re.compile(r"cheat-?\s?sheet|chuleta", re.I)
GOAL = re.compile(r"^(?:1\.\s*)?(objetivos?|objectives?|goals?)\s*$", re.I)
WRITEUP = re.compile(r"\bwrite-?\s?up\b", re.I)
STEPS = re.compile(r"^(?:\d+\.\s*)?(procedimiento|paso a paso|procedure|step by step|steps)\b", re.I)
FRAME = re.compile(r"^(?:\d+\.\s*)?(?:objetivos?|objectives?|goals?|procedimiento|procedure|paso a paso|step by step|steps|comandos?|commands?|tablas?|tables?|"
                   r"resumen|summary|conclusi[oó]n(?:es)?|conclusions?|referencias|references|respuestas?|answers?|flags?)\b", re.I)
NOT_RUN = re.compile(r"representativ|sin ejecutar|no ejecutad|not (?:run|executed)|illustrative", re.I)
OUTPUT = ("", "text", "txt", "output", "console", "plaintext", "csv", "json", "html", "xml")
KINDS = {"theory", "writeup", "walkthrough", "cheatsheet"}
STATUS = {"integrated", "adapted", "duplicate", "not-applicable", "no-writeup", "pending", "gap"}
ROLES = {"main", "alternative", "support"}
COLUMNS = ["file", "heading", "kind", "target", "role", "status", "note"]


def natural(name):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", name)]


class Source:
    """One file of the material."""
    def __init__(self, path, kind, writeup_rule="auto"):
        self.path, self.kind = path, kind
        self.doc = Document.load(path)
        self.writeup = self._writeup(writeup_rule) if kind == "section" else None

    @property
    def name(self):
        return os.path.basename(self.path)

    def _writeup(self, rule):
        heads = self.doc.headings
        if rule != "auto":
            return next((n for n, _, text in heads if re.search(rule, text, re.I)), None)
        for i, (n, level, text) in enumerate(heads):
            is_goal = GOAL.match(text) and any(STEPS.match(t) for _, _, t in heads[i + 1:i + 40])
            if not is_goal and not WRITEUP.search(text):
                continue
            start = n
            if i and heads[i - 1][1] < level and n - heads[i - 1][0] <= 60:
                above, _, _ = heads[i - 1]                  # its own title, with notes in between
                between = [self.doc.line(k) for k in range(above + 1, n)]
                if all(not b.strip() or b.lstrip().startswith((">", "---", "**", "|", "-")) for b in between):
                    start = above
            return start
        for (n, level, _), (_, _, below) in zip(heads[1:], heads[2:]):
            if level == 1 and re.match(r"^1\.\s", below):   # a second title followed by "1. ..."
                return n
        return None

    def commands(self):
        """(command, evidence): ran, no-output or shown, depending on what the file really shows."""
        found = []
        fences = self.doc.fences
        for i, fence in enumerate(fences):
            if fence.lang not in shell.CODE:
                continue
            end = fence.end or len(self.doc.lines)
            rows = self.doc.lines[fence.start:end - 1]
            typed, prompts = shell.without_prompts(rows, fence.lang)
            follows = fences[i + 1] if i + 1 < len(fences) else None
            near = "\n".join(self.doc.lines[end:(follows.start if follows else end)])
            has_output = prompts and any(r.strip() and not t for r, t in zip(rows, typed))
            text = near
            if follows and follows.lang in OUTPUT and follows.start - end <= 6 and not re.search(r"^#", near, re.M):
                has_output = True
                text += "\n".join(self.doc.lines[follows.start:follows.end or follows.start])
            mine = self.writeup is not None and fence.start >= self.writeup
            if mine:
                proof = "ran" if has_output and not NOT_RUN.search(text) else "no-output"
            else:
                proof = "shown" if has_output else "no-output"
            for c in shell.parse("\n".join(typed), fence.lang, fence.start + 1):
                found.append((c, proof))
        return found


class Material:
    def __init__(self, notebook, number):
        self.number, self.config = number, notebook.config["source"]
        root = self.config["root"]
        if not root:
            raise MisfireError("The notebook has no folder with the course material. Set it with /misfire:setup.")
        self.root = os.path.normpath(os.path.join(notebook.root, root))
        if not os.path.isdir(self.root):
            raise MisfireError(f"The folder with the material does not exist: {self.root}")
        self.folder = self._folder()
        self.sections, self.walkthrough, self.cheatsheet = [], None, None
        self._files()

    def _folder(self):
        rule = self.config["module"]
        dirs = sorted((d for d in os.listdir(self.root) if os.path.isdir(os.path.join(self.root, d))), key=natural)
        if rule != "auto":
            hits = fnmatch.filter(dirs, rule.format(n=self.number))
        else:
            hits = [d for d in dirs if re.match(rf"^(?:m[oó]d(?:ulo|ule)?[ _-]*)?0*{self.number}(?!\d)", d, re.I)]
        if len(hits) != 1:
            what = "no folder" if not hits else f"{len(hits)} folders ({', '.join(hits)})"
            raise MisfireError(f"Module {self.number}: {what} in {self.root}. Folders there: {', '.join(dirs) or 'none'}.")
        return os.path.join(self.root, hits[0])

    def _files(self):
        found = []
        for base, dirs, files in os.walk(self.folder):
            dirs[:] = sorted((d for d in dirs if not d.startswith(".")), key=natural)
            found += [os.path.join(base, f) for f in sorted(files, key=natural) if f.lower().endswith((".md", ".markdown", ".txt"))]
        found = [f for f in found if not any(fnmatch.fnmatch(os.path.basename(f), p) for p in self.config["ignore"])]
        cheat = [f for f in found if CHEATSHEET.search(os.path.basename(f))]
        walk = [f for f in found if WALKTHROUGH.search(os.path.basename(f))] if self.config["walkthrough"] == "auto" else \
            [f for f in found if fnmatch.fnmatch(os.path.basename(f), self.config["walkthrough"])]
        if not cheat:                                       # often in a folder of its own, beside the modules
            for d in os.listdir(self.root):
                if CHEATSHEET.search(d) and os.path.isdir(os.path.join(self.root, d)):
                    cheat += [os.path.join(self.root, d, f) for f in os.listdir(os.path.join(self.root, d))
                              if re.match(rf"^0*{self.number}(?!\d)", f) and f.lower().endswith(".md")]
        self.walkthrough = Source(walk[0], "walkthrough") if walk else None
        self.cheatsheet = Source(cheat[0], "cheatsheet") if cheat else None
        skip = set(walk[:1] + cheat[:1])
        self.sections = [Source(f, "section", self.config["writeup"]) for f in found if f not in skip]

    def files(self):
        return self.sections + [s for s in (self.walkthrough, self.cheatsheet) if s]

    def relative(self, source):
        return os.path.relpath(source.path, self.root).replace("\\", "/")

    def proofs(self, sign):
        """Best evidence for each kind of command: signature -> (proof, file, line)."""
        rank = {"ran": 2, "shown": 1, "no-output": 0}
        best = {}
        for source in self.files():
            for c, proof in source.commands():
                key = sign(c)
                if key not in best or rank[proof] > rank[best[key][0]]:
                    best[key] = (proof, self.relative(source), c.line)
        return best


def outline(source):
    """The headings worth a row: the two highest levels of each part of a file, and the steps of a writeup."""
    parts = [(source.kind if source.kind != "section" else "theory", 1, (source.writeup or len(source.doc.lines) + 1) - 1)]
    if source.writeup:
        parts.append(("writeup", source.writeup, len(source.doc.lines)))
    for kind, first, last in parts:
        if not any(source.doc.line(n).strip() for n in range(first, last + 1)):
            continue
        heads = [(level, text) for n, level, text in source.doc.headings if first <= n <= last]
        top = sorted({level for level, _ in heads})[:3 if kind == "writeup" else 2]
        kept = [t for level, t in heads if level in top and not (kind == "writeup" and FRAME.match(t))]
        for text in kept[:40] or [""]:
            yield kind, text


def write_coverage(material, path):
    """Start the coverage table, or add what is missing to one that exists. Returns (rows added, rows in total)."""
    rows = read_coverage(path) or []
    have = {(os.path.basename(r["file"].replace("\\", "/")).lower(), r["kind"].lower(), r["heading"].lower()) for r in rows}
    fresh = [{**dict.fromkeys(COLUMNS, ""), "file": s.name, "heading": heading, "kind": kind, "status": "pending"}
             for s in material.files() for kind, heading in outline(s) if (s.name.lower(), kind, heading.lower()) not in have]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        out.writeheader()
        out.writerows(rows + fresh)
    return len(fresh), len(rows) + len(fresh)


def read_coverage(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8-sig", newline="") as f:
        sample = f.read()
    dialect = ";" if sample.split("\n")[0].count(";") > sample.split("\n")[0].count(",") else ","
    return [{k: (row.get(k) or "").strip() for k in COLUMNS} for row in csv.DictReader(sample.splitlines(), delimiter=dialect)]
