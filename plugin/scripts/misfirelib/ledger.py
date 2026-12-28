"""Close and reopen modules, record reviews and evidence, and guard what is already closed.

Closing is the only way a module gets called done, and a program decides it, not the model that
wrote the notes. If anything is missing it says what, and the module stays open.
"""
import os

from .checks import Checker
from .document import Document
from .notebook import FOLDER, MisfireError, Notebook, names_in, now, read_json, write_json

SEVERITIES = ("S1", "S2", "S3", "S4")
STATES = ("open", "fixed", "accepted", "rejected", "noted")             # noted: the problem is in the material, the notes are fine


def close(notebook, number, without_audit=None):
    """Close a module if every gate passes. Returns (closed, gates, checker)."""
    module = notebook.doc.module(number)
    if not module:
        raise MisfireError(f"Module {number} is not in the notes yet.")
    checker = Checker(notebook)
    checker.run([number])
    gates = checker.gates(number)
    if without_audit is None and any(state != "passed" for state, _ in gates.values()):
        return False, gates, checker
    state = notebook.state()
    state["closed"][str(number)] = {
        "hash": notebook.doc.module_hash(module), "at": now(), "title": module.title, "audited": without_audit is None,
        "reason": without_audit or "", "evidence": dict(checker._evidence.get(number, {})),
        "open": sum(f.module == number and not f.accepted for f in checker.findings),
    }
    notebook.write_state(state, "closed" if without_audit is None else "closed without audit", number, without_audit or "")
    return True, gates, checker


def reopen(notebook, number, reason):
    state = notebook.state()
    if str(number) not in state["closed"]:
        raise MisfireError(f"Module {number} is not closed.")
    if not reason.strip():
        raise MisfireError("Say why the module is reopened: --reason \"...\"")
    del state["closed"][str(number)]
    notebook.write_state(state, "reopened", number, reason)


def accept(notebook, ids, reason):
    """Keep a finding on purpose. The reason stays in the report."""
    if not reason.strip():
        raise MisfireError("Say why it is accepted: --reason \"...\"")
    checker = Checker(notebook)
    known = {f.id: f for f in checker.run()}
    missing = [i for i in ids if i not in known]
    if missing:
        raise MisfireError(f"No finding with this id: {', '.join(missing)}. Run check again, the notes may have changed.")
    if any(known[i].group == "closed" for i in ids):
        raise MisfireError("A change in a closed module cannot be accepted. Undo it, or reopen the module.")
    kept = [a for a in read_json(notebook.path("accepted.json"), []) if a["id"] not in ids]
    kept += [{"id": i, "check": known[i].code, "module": known[i].module, "excerpt": known[i].excerpt, "reason": reason, "at": now()} for i in ids]
    write_json(notebook.path("accepted.json"), kept)
    return [known[i] for i in ids]


def record_review(notebook, number, data):
    """Save what the reviewer agent found, tied to the exact text it read."""
    module = notebook.doc.module(number)
    if not module:
        raise MisfireError(f"Module {number} is not in the notes yet.")
    findings = data.get("findings") if isinstance(data, dict) else data
    if not isinstance(findings, list):
        raise MisfireError('The review must be {"findings": [...]}.')
    clean = []
    for i, f in enumerate(findings, 1):
        if not isinstance(f, dict) or f.get("severity") not in SEVERITIES or f.get("status", "open") not in STATES or not str(f.get("what", "")).strip():
            raise MisfireError(f"Review, finding {i}: it needs severity (S1-S4), what, and status ({', '.join(STATES)}).")
        if f.get("status") in ("accepted", "rejected", "noted") and not str(f.get("reason", "")).strip():
            raise MisfireError(f"Review, finding {i}: say why it is {f['status']} (reason).")
        clean.append({k: f.get(k, "") for k in ("severity", "line", "what", "evidence", "fix", "reason")} | {"status": f.get("status", "open")})
    review = {"module": number, "mode": data.get("mode", "") if isinstance(data, dict) else "", "at": now(),
              "text": notebook.doc.module_hash(module), "findings": clean}
    write_json(notebook.path("review", f"{number:02d}.json"), review)
    return review


def add_evidence(notebook, command, lang, source):
    """Note that a kind of command was checked against documentation."""
    from . import shell
    checker = Checker(notebook)
    found = shell.parse(command, lang, 1)
    if not found:
        raise MisfireError("That does not look like a command.")
    if not source.strip():
        raise MisfireError("Say where it was checked: --source <address or manual page>")
    sign = checker.sign(found[0])
    stored = notebook.evidence()
    stored[sign] = {"source": source, "at": now(), "command": " ".join(command.split())[:200]}
    write_json(notebook.path("evidence.json"), stored)
    return sign


# the guard: it runs before Claude edits a file

def notebook_of(path):
    """The notebook a file belongs to, and whether the file is Misfire's own record of it."""
    folder = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.isdir(os.path.join(folder, FOLDER)):
            for name in names_in(folder):
                nb = Notebook(folder, name)
                same = os.path.normcase(os.path.realpath(path))
                if same == os.path.normcase(os.path.realpath(nb.document)):
                    return nb, False
                if same in (os.path.normcase(os.path.realpath(nb.path(f))) for f in ("state.json", "accepted.json")):
                    return nb, True
        parent = os.path.dirname(folder)
        if parent == folder:
            return None, False
        folder = parent


def guard(event):
    """None if the edit may go on, or the reason to stop it."""
    tool, data = event.get("tool_name", ""), event.get("tool_input") or {}
    path = data.get("file_path") or data.get("notebook_path")
    if tool not in ("Edit", "Write", "MultiEdit") or not path:
        return None
    path = os.path.join(event.get("cwd") or ".", path)
    nb, own = notebook_of(path)
    if nb is None:
        return None
    es = nb.lang == "es"
    if own:
        return ("Este archivo es el registro de Misfire. Cambia el estado con `misfire close`, `reopen` o `accept`, no a mano."
                if es else "This file is Misfire's own record. Change the state with `misfire close`, `reopen` or `accept`, not by hand.")
    state = nb.state()
    if not state["closed"] or not os.path.exists(nb.document):
        return None
    with open(nb.document, "rb") as f:
        before = f.read().decode("utf-8-sig", "replace").replace("\r\n", "\n")
    after = before
    if tool == "Write":
        after = data.get("content", "")
    else:
        for edit in data.get("edits") or [data]:
            old, new = (edit.get(k, "").replace("\r\n", "\n") for k in ("old_string", "new_string"))
            after = after.replace(old, new) if edit.get("replace_all") else after.replace(old, new, 1)
    now_wrong = set(nb.changed_closed(Document(before), state))
    broken = [n for n in nb.changed_closed(Document(after), state) if n not in now_wrong]
    if not broken:
        return None
    names = ", ".join(f"{n} ({state['closed'][str(n)].get('title', '')})" for n in broken)
    if es:
        return (f"Módulo cerrado: {names}. Este cambio lo modificaría. Explica al usuario qué quieres cambiar y por qué, y espera su permiso por "
                f"escrito. Solo entonces: misfire reopen {broken[0]} --reason \"...\"")
    return (f"Closed module: {names}. This edit would change it. Tell the user what you want to change and why, and wait for their written "
            f"permission. Only then: misfire reopen {broken[0]} --reason \"...\"")
