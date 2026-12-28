"""Where everything about a notebook is kept: its settings, its words, its evidence and its state.

A notebook is one Markdown file with the notes of a course. Misfire keeps its own files next to
it, in .misfire/<name>/. Obsidian ignores folders that start with a dot, so backups stay out of
searches and of the graph.
"""
import datetime
import json
import os
import shutil

from .document import Document

FOLDER = ".misfire"
DEFAULTS = {
    "version": 1, "name": "", "document": "", "language": "en", "modules": 0, "course": "",
    "source": {"root": "", "module": "auto", "walkthrough": "auto", "cheatsheet": "auto", "writeup": "auto", "ignore": ["PROMPT*"]},
    "format": {"bom": False, "newline": "lf", "one_line_commands": True, "long_line": 300},
    "prefer": [
        {"use": "nxc", "instead_of": ["crackmapexec", "cme"]},
        {"use": "ligolo-ng", "instead_of": ["chisel"]},
    ],
    "annex": ["annex", "appendix", "alternative", "legacy", "anexo", "alternativa", "legado"],
}


class MisfireError(Exception):
    """A problem to explain to the person, not a crash."""


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def read_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8-sig") as f:
        try:
            return json.load(f)
        except ValueError as e:
            raise MisfireError(f"{path}: not valid JSON ({e})")


def write_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    draft = path + ".tmp"
    with open(draft, "w", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, indent=1, ensure_ascii=False)
        f.write("\n")
    os.replace(draft, path)                                 # never leaves a half-written file


def find_root(start):
    here = os.path.abspath(start)
    while True:
        if os.path.isdir(os.path.join(here, FOLDER)):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent


def names_in(root):
    base = os.path.join(root, FOLDER)
    return sorted(d for d in os.listdir(base) if os.path.exists(os.path.join(base, d, "config.json")))


class Notebook:
    def __init__(self, root, name):
        self.root, self.name = root, name
        self.folder = os.path.join(root, FOLDER, name)
        self.config = json.loads(json.dumps(DEFAULTS))
        stored = read_json(self.path("config.json"), {})
        for key, value in stored.items():
            if isinstance(value, dict) and isinstance(self.config.get(key), dict):
                self.config[key].update(value)
            else:
                self.config[key] = value
        self.document = os.path.normpath(os.path.join(root, self.config["document"]))
        self._doc = None

    @classmethod
    def open(cls, name=None, start="."):
        root = find_root(start)
        names = names_in(root) if root else []
        if not names:
            raise MisfireError("No notebook here yet. Run /misfire:setup first.")
        if name is None:
            if len(names) > 1:
                raise MisfireError(f"There are several notebooks: {', '.join(names)}. Say which one with --notebook.")
            name = names[0]
        if name not in names:
            raise MisfireError(f"There is no notebook called {name}. Notebooks here: {', '.join(names)}.")
        return cls(root, name)

    def path(self, *parts):
        return os.path.join(self.folder, *parts)

    @property
    def lang(self):
        return "es" if self.config["language"].lower().startswith("es") else "en"

    @property
    def doc(self):
        if self._doc is None:
            if not os.path.exists(self.document):
                raise MisfireError(f"The notes file does not exist: {self.document}")
            self._doc = Document.load(self.document)
        return self._doc

    def reload(self):
        self._doc = None
        return self.doc

    def save_config(self):
        write_json(self.path("config.json"), self.config)

    # what has been learnt along the way

    def words(self):
        return read_json(self.path("words.json"), {"ok": [], "lab": []})

    def accepted(self):
        return {a["id"]: a for a in read_json(self.path("accepted.json"), [])}

    def evidence(self):
        return read_json(self.path("evidence.json"), {})

    def review(self, number):
        return read_json(self.path("review", f"{number:02d}.json"), None)

    # state of the modules

    def state(self):
        return read_json(self.path("state.json"), {"closed": {}, "log": []})

    def write_state(self, state, event, number, detail=""):
        state["log"].append({"at": now(), "event": event, "module": number, "detail": detail})
        write_json(self.path("state.json"), state)

    def changed_closed(self, doc=None, state=None):
        """Closed modules whose text is no longer the one that was closed."""
        doc = doc or self.doc
        closed = (state or self.state())["closed"]
        return [int(n) for n, c in closed.items()
                if doc.module(int(n)) is None or doc.module_hash(doc.module(int(n))) != c["hash"]]

    def status(self, number):
        """pending, written, audited, closed or changed."""
        module, closed = self.doc.module(number), self.state()["closed"].get(str(number))
        if closed:
            return "changed" if module is None or self.doc.module_hash(module) != closed["hash"] else "closed"
        if module is None:
            return "pending"
        review = self.review(number)
        return "audited" if review and review.get("text") == self.doc.module_hash(module) else "written"

    def total(self):
        return self.config["modules"] or max([m.number for m in self.doc.modules] + [0])

    def next_step(self):
        """What to do now: (action, module)."""
        states = {n: self.status(n) for n in range(1, self.total() + 1)}
        for wanted, action in ((("written", "audited", "changed"), "audit"), (("pending",), "write")):
            for n, state in states.items():
                if state in wanted:
                    return action, n
        return "done", self.total()

    def backup(self):
        stem, ext = os.path.splitext(os.path.basename(self.document))
        stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H%M")
        target = self.path("backups", f"{stem}.{stamp}.bak{ext}")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        extra = 1
        while os.path.exists(target):
            extra += 1
            target = self.path("backups", f"{stem}.{stamp}-{extra}.bak{ext}")
        shutil.copyfile(self.document, target)
        copy = Document.load(target)
        if copy.sha256 != Document.load(self.document).sha256:
            raise MisfireError("The backup is not identical to the notes. Nothing else was done.")
        return target, copy

    def last_backup(self):
        folder = self.path("backups")
        files = [os.path.join(folder, f) for f in os.listdir(folder)] if os.path.isdir(folder) else []
        return max(files, key=os.path.getmtime) if files else None
