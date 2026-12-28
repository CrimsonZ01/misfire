"""The word list: like a spell checker, but for names that only exist in a lab.

Looking for lab names with patterns misses most of them, because a share called HarvestPlans
looks like any other word. So nothing is guessed: every word of the code that is not already
known gets listed once, and somebody decides whether it is ordinary or belongs to the lab.
"""
import collections
import os
import re

from .document import PLACEHOLDER
from .helpdb import DATA

QUOTED = re.compile(r"""["'“«]([^"'“”«»\n]{3,40})["'”»]""")
WORD = re.compile(r"[^\W\d_][\w$]*(?:[.\-][\w$]+)*")
STANDARD = re.compile(r"^(?:T\d{4}(?:\.\d{3})?|TA\d{4}|CVE-\d+-\d+|CWE-\d+|KB\d+|MS\d\d-\d{3}|ESC\d+|RFC\d+|M\d{1,2}|SHA\d+|x\d\d|v?\d[\d.]*)$", re.I)
HEXISH = re.compile(r"^(?:0x)?[0-9a-fA-F]{6,}$")
B64 = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])[A-Za-z0-9+/]{24,}={0,2}$")
URL = re.compile(r"\b(?:https?|ftp|ldaps?|smb)://\S+", re.I)
ODD = re.compile(r"^(?:[A-Z][a-z]+[A-Z]\w+|[a-z]{3,}\.[a-z]{3,}|[A-Z]{2,}(?:-[A-Z0-9]+)+|[A-Z]{4,})$")     # HarvestPlans, basil.thyme, PLUM-DC
PHRASE = re.compile(r"^[A-ZÁÉÍÓÚÑ][\w$-]*(?: [\w$-]+){1,4}$")


def distinctive(word):
    """A name rather than prose: it has digits, underscores or capitals in odd places."""
    return bool(re.search(r"\d|_|\$|[a-z][A-Z]|^[A-Z]{2,}[a-z]", word)) or (word.isupper() and len(word) > 2) or "." in word[1:-1]


def vocabulary(db):
    known = set()
    with open(os.path.join(DATA, "vocabulary.txt"), encoding="utf-8") as f:
        for line in f:
            if not line.startswith("#"):
                known.update(line.lower().split())
    known |= db.system | {a for a in db.aliases}
    for tool, entry in db.tools.items():
        known.add(tool.lower())
        for page in entry["help"].values():
            known.update(o.lstrip("-/+").lower() for o in page["options"])
            known.update(s.lower() for s in page["subcommands"])
        for modules in entry.get("modules", {}).values():
            for name, options in modules.items():
                known.add(name.lower())
                known.update(o.lower() for o in options)
    for name, params in db.cmdlets.values():
        known.add(name.lower())
        known.update(p.lstrip("-").lower() for p in params)
    return known


def is_known(word, known):
    low = word.lower().strip("$.-")
    if low in known or word.lower() in known or len(low) < 3:
        return True
    parts = [p for p in re.split(r"[.\-_$]", low) if p]
    return len(parts) > 1 and all(p in known or len(p) < 3 or p.isdigit() for p in parts)


def inventory(doc, known, module=None):
    """Words not known yet: word -> {'count', 'line', 'module', 'sample'}"""
    found = collections.OrderedDict()

    def add(word, n):
        word = word.strip(".-")
        if len(word) < 3 or STANDARD.match(word) or HEXISH.match(word) or B64.match(word) or is_known(word, known):
            return
        entry = found.setdefault(word, {"count": 0, "line": n, "module": doc.module_at(n), "sample": " ".join(doc.line(n).split())[:110]})
        entry["count"] += 1

    first, last = 1, len(doc.lines)
    if module is not None:
        m = doc.module(module)
        if not m:
            return found
        first, last = m.start, m.end
    for n in range(first, last + 1):
        kind = doc.kind[n]
        if kind in ("", "fence", "legend"):
            continue
        line = URL.sub(" ", doc.line(n))
        if kind == "code":
            pieces = [line]
            prose = ""
        else:
            pieces = [URL.sub(" ", s) for _, s in doc.spans(n)]
            prose = re.sub(r"(`+).+?\1", " ", line)
        for piece in pieces:
            clean = PLACEHOLDER.sub(" ", piece)
            comment = re.match(r"^\s*(#|//|::|rem\b)", clean, re.I) if kind == "code" else None
            if PHRASE.match(clean.strip()) and not is_known_phrase(clean.strip(), known):
                add_phrase(found, doc, clean.strip(), n)
            for m in QUOTED.finditer(clean):
                if PHRASE.match(m.group(1)) and not is_known_phrase(m.group(1), known):
                    add_phrase(found, doc, m.group(1), n)
                elif comment and re.match(r"^[\w.$-]+$", m.group(1)):
                    add(m.group(1), n)
            for token in clean.split():
                if token.startswith("-") and not re.search(r"[=:]", token):
                    continue                                # an option name, checked elsewhere
                for w in WORD.findall(token):
                    if not comment or distinctive(w):
                        add(w, n)
        for w in WORD.findall(PLACEHOLDER.sub(" ", prose)):
            if re.search(r"\d", w) and re.search(r"[A-Z]", w) or "_" in w or "$" in w or ODD.match(w.strip(".-")):
                add(w, n)                                   # DC2 in the middle of a sentence
    return found


def is_known_phrase(text, known):
    return all(is_known(w, known) for w in re.findall(r"[\w$-]+", text))


def add_phrase(found, doc, text, n):
    entry = found.setdefault(text, {"count": 0, "line": n, "module": doc.module_at(n), "sample": " ".join(doc.line(n).split())[:110]})
    entry["count"] += 1


def lab_pattern(names):
    """One expression that finds any lab name as a whole word, in any case, also inside <...>."""
    names = sorted({n for n in names if len(n) > 1}, key=len, reverse=True)
    if not names:
        return None
    return re.compile(r"(?<![^\W_])(?:" + "|".join(re.escape(n) for n in names) + r")(?![^\W_])", re.I)
