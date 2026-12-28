import json
import os
import pathlib
import shutil
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugin" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True

from misfirelib.checks import Checker  # noqa: E402
from misfirelib.notebook import Notebook  # noqa: E402

LEGEND = """# Course

## Placeholder legend

| Placeholder | What it is | Format | Made-up example | Do not confuse with |
|---|---|---|---|---|
| `<DOMAIN>` | Domain | FQDN | `north.example` | — |
| `<DOMAIN_DN>` | Domain in LDAP format | DN | `DC=north,DC=example` | — |
| `<RHOST>` | Machine | IP | `192.0.2.40` | — |
| `<USER>` | Account | name | `u.example` | — |
| `<PASS>` | Password | text | `Example-Key-1` | — |

---

"""


def module(number=1, total=1, body="", title="Module"):
    return f"## {title} {number}\n\n> Module {number}/{total} — Course\n\n{body}\n"


class Notes:
    """A notebook in a temporary folder."""
    def __init__(self, body="", text=None, material=None, **config):
        self.root = tempfile.mkdtemp(prefix="misfire-")
        self.path = os.path.join(self.root, "notes.md")
        self.write(text if text is not None else LEGEND + module(body=body))
        for name, content in (material or {}).items():
            target = os.path.join(self.root, "material", name)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
        folder = os.path.join(self.root, ".misfire", "test")
        os.makedirs(folder)
        settings = {"name": "test", "document": "notes.md", "language": "en", "modules": 0, **({"source": {"root": "material"}} if material else {}), **config}
        with open(os.path.join(folder, "config.json"), "w", encoding="utf-8") as f:
            json.dump(settings, f)

    def write(self, text):
        data = text if isinstance(text, bytes) else text.encode("utf-8")
        with open(self.path, "wb") as f:
            f.write(data)

    def read(self):
        with open(self.path, encoding="utf-8") as f:
            return f.read()

    def notebook(self):
        return Notebook.open(None, self.root)

    def check(self, *modules):
        return Checker(self.notebook()).run(list(modules) or None)

    def codes(self, *modules):
        return sorted({f.code for f in self.check(*modules)} - {"new-words", "unused"})

    def __enter__(self):
        return self

    def __exit__(self, *_):
        shutil.rmtree(self.root, ignore_errors=True)
