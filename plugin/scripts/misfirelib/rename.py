"""Placeholders of a whole document: list them, rename them all at once, and prove nothing else changed.

A program does the renaming because it is where a model slips: it skips one appearance out of two
hundred, or turns A into B and then B into C. Here every change is decided by position before the
first one is written.
"""
import collections
import csv
import difflib
import os
import re

from . import shell
from .document import NAME, PLACEHOLDER
from .helpdb import read_json
from .notebook import MisfireError, read_json as read_file

COLUMNS = ["module", "section", "line", "column", "where", "placeholder", "command", "tool", "parameter"]
BARE = re.compile(r"(?<![\\\w])<([A-Z][A-Z0-9_]+)>")


def bare(doc):
    """<NAMES> in plain text, without backticks: (line, column, name). A Markdown page shows nothing there."""
    for n, line in enumerate(doc.lines, 1):
        if doc.kind[n] in ("text", "table", "heading") and "<" in line:
            hidden = [(col, col + len(span)) for col, span in doc.spans(n)]
            for m in BARE.finditer(line):
                if not any(a <= m.start() + 1 < b for a, b in hidden):
                    yield n, m.start() + 1, m.group(1)


def appearances(doc):
    return sorted(list(doc.placeholders()) + [(n, col, name, "text") for n, col, name in bare(doc)])


def second_count(doc, names):
    """The same total, counted without the parser: it only looks for the letters."""
    rows = [line for n, line in enumerate(doc.lines, 1) if doc.kind[n] != "legend"]
    return {name: sum(row.count(f"<{name}>") for row in rows) for name in names}


def inventory(doc, db, path):
    by_line = collections.defaultdict(list)
    for c in shell.commands_in(doc, db.named):
        by_line[c.line].append(c)
    found, counts = appearances(doc), collections.Counter()
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f, delimiter=";")
        out.writerow(COLUMNS)
        for n, col, name, where in found:
            counts[name] += 1
            c = next((c for c in by_line[n] if f"<{name}>" in c.raw), None)
            option = next((o for o, v in c.options() if v and f"<{name}>" in v), "") if c else ""
            trail = doc.section_of(n)
            out.writerow([doc.module_at(n), trail[0][1] if trail else "", n, col, where, name, (c.raw if c else doc.line(n).strip())[:300], c.tool if c else "", option])
    again = second_count(doc, counts)
    return counts, {name: [counts[name], again[name]] for name in counts if counts[name] != again[name]}


def clean_name(name):
    return name.strip().strip("<>")


def load_changes(path):
    """{"USERNAME": "USER", "TARGET": {"RHOST": [22, 23], "TARGET_USER": "rest"}}"""
    data = read_file(path, None)
    if not isinstance(data, dict) or not data:
        raise MisfireError(f'{path}: it has to be like {{"OLD": "NEW", "TARGET": {{"RHOST": [22, 23], "TARGET_USER": "rest"}}}}')
    changes = {}
    for old, new in data.items():
        if isinstance(new, str):
            new = {new: "rest"}
        if not isinstance(new, dict):
            raise MisfireError(f"{old}: the new name is a text, or one list of lines for each new name")
        changes[clean_name(old)] = {clean_name(k): v for k, v in new.items()}
    return changes


def plan(nb, changes):
    """[(line, column, old, new)], or an error that says exactly what does not fit."""
    doc, where = nb.doc, collections.defaultdict(list)
    for n, col, name, _ in appearances(doc):
        where[name].append((n, col))
    wrong, edits = [], []
    for old, targets in changes.items():
        if old not in where:
            wrong.append(f"<{old}> is not in the notes")
            continue
        lines, given = {n for n, _ in where[old]}, {}
        rest = [new for new, which in targets.items() if which == "rest"]
        if len(rest) > 1:
            wrong.append(f"<{old}>: only one name can take the rest")
        for new, which in targets.items():
            if not NAME.match(new):
                wrong.append(f"<{new}> breaks the naming rule: capitals, digits and underscores")
            for n in [] if which == "rest" else which:
                if n not in lines:
                    wrong.append(f"<{old}> is not on line {n}")
                elif given.setdefault(n, new) != new:
                    wrong.append(f"<{old}> on line {n} has two new names")
        missing = sorted(lines - set(given))
        if missing and not rest:
            wrong.append(f"<{old}> is also on lines {', '.join(map(str, missing[:12]))}: say what it becomes there")
        elif not wrong:
            edits += [(n, col, old, given.get(n) or rest[0]) for n, col in where[old]]
    closed = nb.state()["closed"]
    touched = sorted({doc.module_at(n) for n, _, old, new in edits if old != new} & {int(k) for k in closed})
    if touched:
        wrong.append(f"closed modules would change: {', '.join(map(str, touched))}. Reopen them first, with permission")
    if wrong:
        raise MisfireError("Nothing was changed.\n  " + "\n  ".join(wrong))
    return sorted(e for e in edits if e[2] != e[3])


def apply(nb, edits):
    """Write the changes. Line endings and BOM stay as they were."""
    with open(nb.document, "rb") as f:
        raw = f.read()
    mark = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    rows = raw[len(mark):].decode("utf-8").split("\n")
    for n, col, old, new in reversed(edits):                # from the end, so the columns stay true
        row, start = rows[n - 1], col - 1
        if row[start:start + len(old) + 2] != f"<{old}>":
            raise MisfireError(f"Nothing was changed. Line {n} is not what it was: <{old}> is not in column {col}")
        rows[n - 1] = row[:start] + f"<{new}>" + row[start + len(old) + 2:]
    draft = nb.document + ".tmp"
    with open(draft, "wb") as f:
        f.write(mark + "\n".join(rows).encode("utf-8"))
    os.replace(draft, nb.document)
    return nb.reload()


def differences(old, new):
    """What changed apart from the names: (lines in the modules, lines in the introduction)."""
    def split(doc):
        first = doc.modules[0].start if doc.modules else 1
        rows = [(n, PLACEHOLDER.sub("<•>", line)) for n, line in enumerate(doc.lines, 1) if doc.kind[n] != "legend"]
        return [t for n, t in rows if n < first], [t for n, t in rows if n >= first]
    diff = lambda a, b: [r for r in difflib.unified_diff(a, b, lineterm="", n=0) if r[:1] in "+-" and r[:3] not in ("+++", "---")]
    (intro_old, body_old), (intro_new, body_new) = split(old), split(new)
    return diff(body_old, body_new), diff(intro_old, intro_new)


def legend_rows(doc, lang, missing_only=True):
    """Legend for the names that are used and nobody defines: {module or 0: [rows]}. Known names come filled in."""
    base = {row[0]: row for group in read_json("legend.json") for row in group["rows"]}
    defined = {(e.name, e.scope) for e in doc.legend}
    modules = collections.defaultdict(set)
    for n, _, name, _ in appearances(doc):
        if NAME.match(name):
            modules[name].add(doc.module_at(n))
    pick, tables, unknown = (lambda v: v[lang] if isinstance(v, dict) else v), collections.defaultdict(list), []
    for name, used in sorted(modules.items()):
        if missing_only and ((name, 0) in defined or all((name, m) in defined for m in used)):
            continue
        scope = next(iter(used)) if len(used) == 1 else 0
        if name in base:
            _, meaning, fmt, example, other = base[name]
            tables[scope].append(f"| `<{name}>` | {pick(meaning)} | {pick(fmt)} | `{example}` | {', '.join(f'`<{o}>`' for o in other) or '—'} |")
        else:
            unknown.append(name)
            tables[scope].append(f"| `<{name}>` | ? | ? | ? | — |")
    return tables, unknown
