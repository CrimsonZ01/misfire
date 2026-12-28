"""Command line of Misfire. The skills call it; you can also use it on its own."""
import argparse
import collections
import json
import os
import re
import sys

from . import ledger, rename, report, setup, shell, text, words
from .checks import BLOCKING, Checker
from .sources import Material, write_coverage
from .document import Document
from .helpdb import HelpDB, signature
from .notebook import MisfireError, Notebook, write_json

SAY = {
    "none here": ("The notes are clean: no findings.", "Los apuntes están limpios: ningún aviso."),
    "summary": ("{n} findings: {counts}. {accepted} accepted.", "{n} avisos: {counts}. {accepted} aceptados."),
    "more": ("... and {n} more. Use --limit 0 to see them all, or --json.", "... y {n} más. Usa --limit 0 para verlos todos, o --json."),
    "backing": ("What backs the commands", "Qué respalda los comandos"),
    "next": ("Next", "Siguiente"), "all done": ("Every module is closed.", "Todos los módulos están cerrados."),
    "closed": ("Module {n} closed.", "Módulo {n} cerrado."), "not closed": ("Module {n} stays open. What is missing:", "El módulo {n} sigue abierto. Falta esto:"),
    "backup": ("Backup: {path}\n{lines} lines, {bytes} bytes, SHA-256 {sha}", "Copia: {path}\n{lines} líneas, {bytes} bytes, SHA-256 {sha}"),
    "no backup": ("There is no backup yet. Make one with: misfire backup", "Todavía no hay ninguna copia. Haz una con: misfire backup"),
    "same tech": ("No command or option was lost.", "No se ha perdido ningún comando ni ninguna opción."), "lost": ("Gone from the notes", "Ya no está en los apuntes"), "new": ("New in the notes", "Nuevo en los apuntes"),
    "values": ("Values of options that are gone", "Valores de opciones que ya no están"),
    "by hand": ("Warnings, explanations and steps are not compared. Read them next to the backup.", "Los avisos, las explicaciones y los pasos no se comparan. Léelos junto a la copia."),
    "only names": ("In the modules, only placeholders changed.", "En los módulos solo han cambiado los placeholders."),
    "not only names": ("{n} lines of the modules changed in something other than a placeholder:", "{n} líneas de los módulos cambian en algo más que un placeholder:"),
    "intro changed": ("Before module 1, the legend included: {plus} lines added, {minus} removed.", "Antes del módulo 1, leyenda incluida: {plus} líneas añadidas, {minus} quitadas."),
    "more lines": ("... and {n} more. Use --limit 0 to see them all.", "... y {n} más. Usa --limit 0 para verlas todas."),
    "saved words": ("Saved. The notebook has {ok} ordinary words and {lab} names from the lab.", "Guardado. El cuaderno tiene {ok} palabras normales y {lab} nombres del laboratorio."),
    "coverage": ("{path}\n{new} rows added as pending, {total} in total. Fill in target, role and status in each one.", "{path}\n{new} filas añadidas como pending, {total} en total. Rellena target, role y status en cada una."),
    "general": ("General legend", "Leyenda general"), "of module": ("Table of module {n}", "Tabla del módulo {n}"),
    "all defined": ("Every placeholder has a definition.", "Todos los placeholders tienen definición."),
    "to fill": ("Without a definition of their own, fill them in: {names}", "Sin definición propia, rellénalos: {names}"),
    "words left": ("{n} words to sort. For each one: ordinary (--ok) or a name from the lab (--lab).", "{n} palabras por clasificar. Para cada una: normal (--ok) o nombre del laboratorio (--lab)."),
    "words done": ("No words left to sort.", "No quedan palabras por clasificar."),
    "without audit": ("closed without audit", "cerrado sin auditar"), "backed": ("backed", "respaldado"),
}


def say(nb, key, **values):
    return text.pick(SAY[key], nb.lang).format(**values)


def numbers(value):
    found = []
    for part in value.replace(",", " ").split():
        a, _, b = part.partition("-")
        if not a.isdigit() or (b and not b.isdigit()):
            raise MisfireError(f"Not a module number: {part}")
        found += range(int(a), int(b or a) + 1)
    return found


def share(counter):
    """Percentage of checkable commands with something behind them."""
    total = sum(v for k, v in counter.items() if k != "system")
    return round(100 * sum(counter[k] for k in ("help", "ran", "docs")) / total) if total else None


def print_findings(nb, findings, limit):
    lang = nb.lang
    live = [f for f in findings if not f.accepted]
    if not live:
        print(say(nb, "none here"))
    for f in live[:limit or None]:
        where = f"M{f.module} L{f.line}" if f.module else f"L{f.line}"
        print(f"{f.severity}  {where:<13} {f.message(lang)}")
        if f.excerpt:
            print(f"    {f.id}      {f.excerpt[:150]}")
    if limit and len(live) > limit:
        print(say(nb, "more", n=len(live) - limit))
    if findings:
        counts = collections.Counter(f.severity for f in live)
        print("\n" + say(nb, "summary", n=len(live), counts=", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "0", accepted=len(findings) - len(live)))


def print_gates(nb, gates):
    for name, (state, count) in gates.items():
        mark = {"passed": "[x]", "failed": "[ ]", "waiting": "[?]"}[state]
        print(f"  {mark} {text.pick(text.GROUPS[name], nb.lang):<40} {text.word(state, nb.lang)}{f' ({count})' if count else ''}")


def cmd_init(a):
    nb, new = setup.create(a.root, a.name, a.document, a.source, a.modules, a.language, a.course or "", a.bom, a.newline)
    print(json.dumps({"notebook": nb.name, "folder": nb.folder, "document": nb.document, "created_document": new, "modules_found": len(nb.doc.modules),
                      "legend_entries": len(nb.doc.legend), "format": nb.config["format"], "source": nb.config["source"]["root"]}, indent=1, ensure_ascii=False))


def cmd_status(a):
    nb = Notebook.open(a.notebook, a.root)
    closed = nb.state()["closed"]
    rows = []
    for n in range(1, nb.total() + 1):
        m, state = nb.doc.module(n), nb.status(n)
        info = closed.get(str(n), {})
        evidence = collections.Counter(info.get("evidence", {}))
        rows.append({"module": n, "title": m.title if m else "", "state": state, "closed_at": info.get("at", ""), "audited": info.get("audited"), "backed": share(evidence)})
    action, number = nb.next_step()
    if a.json:
        return print(json.dumps({"notebook": nb.name, "document": nb.document, "modules": rows, "next": {"action": action, "module": number}}, indent=1, ensure_ascii=False))
    print(f"{nb.name}  {nb.document}\n")
    for r in rows:
        state = say(nb, "without audit") if r["state"] == "closed" and r["audited"] is False else text.word(r["state"], nb.lang)
        extra = f"{r['closed_at']}  {str(r['backed']) + '% ' + say(nb, 'backed') if r['backed'] is not None else ''}" if r["state"] == "closed" else ""
        print(f"{r['module']:>3}  {r['title'][:48]:<48}  {state:<24}{extra}".rstrip())
    print(f"\n{say(nb, 'next')}: " + (say(nb, "all done") if action == "done" else f"/misfire:{action} {number}"))


def cmd_sources(a):
    nb = Notebook.open(a.notebook, a.root)
    m = Material(nb, a.module)
    rows = []
    for s in m.files():
        commands = s.commands()
        mine = [(c, p) for c, p in commands if s.writeup and c.line >= s.writeup]
        rows.append({"file": m.relative(s), "kind": s.kind, "lines": len(s.doc.lines), "bytes": s.doc.bytes, "writeup_starts": s.writeup, "commands": len(commands),
                     "run_in_writeup": sum(p == "ran" for _, p in mine), "without_output_in_writeup": sum(p == "no-output" for _, p in mine)})
    data = {"module": a.module, "folder": m.folder, "sections": len(m.sections), "with_writeup": sum(bool(s.writeup) for s in m.sections),
            "walkthrough": m.relative(m.walkthrough) if m.walkthrough else None, "cheatsheet": m.relative(m.cheatsheet) if m.cheatsheet else None, "files": rows}
    if a.json:
        return print(json.dumps(data, indent=1, ensure_ascii=False))
    print(f"{m.folder}\n")
    for r in rows:
        writeup = f"writeup L{r['writeup_starts']}, {r['run_in_writeup']} run, {r['without_output_in_writeup']} without output" if r["writeup_starts"] else ("no writeup" if r["kind"] == "section" else r["kind"])
        print(f"  {r['file']:<70} {r['lines']:>5} lines  {writeup}")


def cmd_coverage(a):
    nb = Notebook.open(a.notebook, a.root)
    path = nb.path("coverage", f"{a.module:02d}.csv")
    new, total = write_coverage(Material(nb, a.module), path)
    print(say(nb, "coverage", path=path, new=new, total=total))


def cmd_legend(a):
    nb = Notebook.open(a.notebook, a.root)
    if a.all:
        return print(setup.legend(nb.lang))
    tables, unknown = rename.legend_rows(nb.doc, nb.lang)
    if not tables:
        return print(say(nb, "all defined"))
    columns = setup.HEAD[nb.lang][1]
    for module in sorted(tables):
        print(f"{say(nb, 'of module', n=module) if module else say(nb, 'general')}\n")
        print("\n".join(["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)] + tables[module]) + "\n")
    if unknown:
        print(say(nb, "to fill", names=", ".join(f"<{n}>" for n in unknown)))


def print_summary(nb, findings):
    """One row per module, one column per group: where there is still work."""
    groups = [g for g in text.GROUPS if g != "review"]
    count = collections.Counter((f.module, f.group) for f in findings if not f.accepted and (f.severity in BLOCKING or f.code == "new-words"))
    head = [text.pick(text.GROUPS[g], nb.lang).split(" ")[0][:12] for g in groups]
    print(f"{'':>3}  {'':<44}" + "".join(f"{h:>14}" for h in head))
    for n, title in [(0, "")] + [(m.number, m.title) for m in nb.doc.modules]:
        if n or any(count[0, g] for g in groups):
            print(f"{n or '':>3}  {title[:44]:<44}" + "".join(f"{count[n, g] or '.':>14}" for g in groups))


def cmd_check(a):
    nb = Notebook.open(a.notebook, a.root)
    checker = Checker(nb)
    findings = checker.run(a.modules or None)
    if a.summary:
        return print_summary(nb, findings)
    evidence = {n: dict(c) for n, c in sorted(checker._evidence.items()) if not a.modules or n in a.modules}
    blocking = [f for f in findings if not f.accepted and (f.severity in ("S1", "S2", "S3") or f.code == "new-words")]
    if a.json:
        print(json.dumps({"document": nb.document, "sha256": nb.doc.sha256, "findings": [f.as_dict(nb.lang) for f in findings], "evidence": evidence,
                          "gates": {n: {k: v[0] for k, v in checker.gates(n).items()} for n in (a.modules or [m.number for m in nb.doc.modules])}}, indent=1, ensure_ascii=False))
    else:
        print_findings(nb, findings, a.limit)
        total = sum((collections.Counter(c) for c in evidence.values()), collections.Counter())
        if total:
            print(f"\n{say(nb, 'backing')}:")
            for key in ("help", "ran", "docs", "labelled", "shown", "none", "system"):
                if total[key]:
                    print(f"  {total[key]:>5}  {text.word(key, nb.lang)}")
    return 1 if blocking else 0


def cmd_words(a):
    nb = Notebook.open(a.notebook, a.root)
    stored = nb.words()
    if a.file:
        with open(a.file, encoding="utf-8-sig") as f:
            data = json.load(f)
        a.ok, a.lab = (a.ok or []) + data.get("ok", []), (a.lab or []) + data.get("lab", [])
    if a.trust:
        checker = Checker(nb)
        for n in numbers(a.trust):
            a.ok = (a.ok or []) + [w for w, e in words.inventory(nb.doc, checker.known_here, n).items() if e["module"] == n]
    if a.ok or a.lab:
        ok, lab = set(stored["ok"]) | set(a.ok or []), set(stored["lab"]) | set(a.lab or [])
        ok -= set(a.lab or [])
        lab -= set(a.ok or [])
        write_json(nb.path("words.json"), {"ok": sorted(ok, key=str.lower), "lab": sorted(lab, key=str.lower)})
        if not a.json:
            print(say(nb, "saved words", ok=len(ok), lab=len(lab)))
    left = words.inventory(nb.doc, Checker(nb).known_here, a.module)
    if a.json:
        return print(json.dumps([{"word": w, **e} for w, e in left.items()], indent=1, ensure_ascii=False))
    if not left:
        return print(say(nb, "words done"))
    print(say(nb, "words left", n=len(left)) + "\n")
    for w, e in list(left.items())[:a.limit or None]:
        print(f"  {w:<34} L{e['line']:<6} {e['sample']}")


def cmd_backup(a):
    nb = Notebook.open(a.notebook, a.root)
    path, copy = nb.backup()
    print(say(nb, "backup", path=path, lines=len(copy.lines), bytes=copy.bytes, sha=copy.sha256))


def technical(doc, db, module):
    return {signature(c, db): c for c in shell.commands_in(doc, db.named) if module is None or c.module == module}


def option_values(doc, db, module):
    """Numbers given to an option, such as hashcat -m 13100: changing one changes the command and not its options."""
    found = {}
    for c in shell.commands_in(doc, db.named):
        if module is None or c.module == module:
            for option, value in c.options():
                if value and re.match(r"^\d{1,6}$", value):
                    found.setdefault((db.canonical(c.tool), option, value), c.line)
    return found


def cmd_compare(a):
    nb = Notebook.open(a.notebook, a.root)
    old_path = a.backup or nb.last_backup()
    if not old_path:
        raise MisfireError(say(nb, "no backup"))
    old, db = Document.load(old_path), HelpDB(os.path.join(nb.root, ".misfire", "help"))
    before, after = technical(old, db, a.module), technical(nb.doc, db, a.module)
    gone, fresh = sorted(set(before) - set(after)), sorted(set(after) - set(before))
    had, has = option_values(old, db, a.module), option_values(nb.doc, db, a.module)
    values = [(line, f"{tool} {option} {value}") for (tool, option, value), line in sorted(had.items(), key=lambda x: x[1])
              if (tool, option, value) not in has and any(k[:2] == (tool, option) for k in has)]
    if a.json:
        return print(json.dumps({"backup": old_path, "lost": [{"command": s, "line": before[s].line, "text": before[s].raw} for s in gone],
                                 "values_lost": [{"line": n, "value": v} for n, v in values], "new": fresh}, indent=1, ensure_ascii=False))
    print(old_path)
    if not gone:
        print(say(nb, "same tech"))
    for title, names, source, doc in (("lost", gone, before, old), ("new", fresh, after, nb.doc)):
        if names:
            print(f"\n{say(nb, title)} ({len(names)}):")
            for s in names:
                print(f"  L{source[s].line:<6} {' '.join(doc.line(source[s].line).split())[:140]}")
    if values:
        print(f"\n{say(nb, 'values')} ({len(values)}):")
        for line, value in values:
            print(f"  L{line:<6} {value}")
    print("\n" + say(nb, "by hand"))
    return 1 if gone else 0


def cmd_placeholders(a):
    nb = Notebook.open(a.notebook, a.root)
    if a.what == "inventory":
        path = a.output or nb.path("placeholders.csv")
        counts, unlike = rename.inventory(nb.doc, HelpDB(os.path.join(nb.root, ".misfire", "help")), path)
        print(json.dumps({"file": path, "names": len(counts), "appearances": sum(counts.values()), "second_count": sum(counts.values()) - sum(a - b for a, b in unlike.values()),
                          "do_not_match": unlike, "by_name": dict(counts.most_common())}, indent=1, ensure_ascii=False))
        return 1 if unlike else 0
    if a.what in ("plan", "apply"):
        if not a.map:
            raise MisfireError("Say which changes: --map <file.json>")
        edits = rename.plan(nb, rename.load_changes(a.map))
        total = len(rename.appearances(nb.doc))
        done = collections.Counter((old, new) for _, _, old, new in edits)
        old_rows = sorted({e.line for e in nb.doc.legend if e.name in {old for old, _ in done}})
        if a.what == "apply":
            if not nb.last_backup():
                raise MisfireError(say(nb, "no backup"))
            rename.apply(nb, edits)
        now = len(rename.appearances(nb.doc))
        print(json.dumps({"written": a.what == "apply", "changes": {f"{old} -> {new}": n for (old, new), n in sorted(done.items())}, "lines": len({e[0] for e in edits}),
                          "appearances_before": total, "appearances_after": now, "legend_lines_to_rewrite": old_rows}, indent=1, ensure_ascii=False))
        return 0 if now == total else 1
    old_path = a.backup or nb.last_backup()
    if not old_path:
        raise MisfireError(say(nb, "no backup"))
    body, intro = rename.differences(Document.load(old_path), nb.doc)
    print(say(nb, "not only names", n=len(body)) if body else say(nb, "only names"))
    for line in body[:a.limit or None]:
        print("  " + line[:170])
    if a.limit and len(body) > a.limit:
        print("  " + say(nb, "more lines", n=len(body) - a.limit))
    if intro:
        print(say(nb, "intro changed", plus=sum(r[0] == "+" for r in intro), minus=sum(r[0] == "-" for r in intro)))
    return 1 if body else 0


def cmd_review(a):
    nb = Notebook.open(a.notebook, a.root)
    with open(a.file, encoding="utf-8-sig") as f:
        try:
            data = json.load(f)
        except ValueError as e:
            raise MisfireError(f"{a.file}: not valid JSON ({e})")
    review = ledger.record_review(nb, a.module, data)
    counts = collections.Counter(f["status"] for f in review["findings"])
    print(json.dumps({"module": a.module, "text": review["text"][:12], "findings": dict(counts)}))


def cmd_evidence(a):
    nb = Notebook.open(a.notebook, a.root)
    print(ledger.add_evidence(nb, a.command, a.lang, a.source))


def cmd_accept(a):
    nb = Notebook.open(a.notebook, a.root)
    for f in ledger.accept(nb, a.ids, a.reason):
        print(f"{f.id}  {f.message(nb.lang)}")


def cmd_close(a):
    nb = Notebook.open(a.notebook, a.root)
    done, gates, checker = ledger.close(nb, a.module, a.without_audit)
    print(say(nb, "closed" if done else "not closed", n=a.module))
    print_gates(nb, gates)
    evidence = checker._evidence.get(a.module)
    if evidence:
        print(f"\n{say(nb, 'backing')}:")
        for key in ("help", "ran", "docs", "labelled", "shown", "none", "system"):
            if evidence[key]:
                print(f"  {evidence[key]:>5}  {text.word(key, nb.lang)}")
    return 0 if done else 1


def cmd_reopen(a):
    nb = Notebook.open(a.notebook, a.root)
    ledger.reopen(nb, a.module, a.reason)
    print(json.dumps({"reopened": a.module, "reason": a.reason}, ensure_ascii=False))


def cmd_report(a):
    nb = Notebook.open(a.notebook, a.root)
    path = a.output or nb.path("report.html")
    report.write(nb, path, a.language)
    print(path)


def cmd_tools(a):
    nb = Notebook.open(a.notebook, a.root)
    db = HelpDB(os.path.join(nb.root, ".misfire", "help"))
    used = collections.Counter(db.canonical(c.tool) for c in shell.commands_in(nb.doc) if not c.is_cmdlet and not db.is_system(c.tool)
                               and (c.options() or db.knows(c.tool)) and re.match(r"^[A-Za-z][\w.+-]*$", c.tool))
    lines = [t for t, _ in used.most_common()]
    if a.output:
        with open(a.output, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    print(json.dumps({"tools": len(lines), "with_known_options": sum(db.knows(t) for t in lines), "unknown": [t for t in lines if not db.knows(t)][:60], "file": a.output}, indent=1))


def cmd_guard(a):
    try:
        reason = ledger.guard(json.load(sys.stdin))
    except Exception as e:                                  # a guard that crashes must not stop anybody's work
        print(f"misfire guard: {e}", file=sys.stderr)
        return 0
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))
    return 0


def parser():
    p = argparse.ArgumentParser(prog="misfire", description="Checks cybersecurity notes: commands, placeholders, lab names, coverage and closed modules.")
    p.add_argument("--root", default=".", help="folder with the notes (default: this one, or the nearest above it)")
    p.add_argument("--notebook", help="which notebook, if the folder has several")
    sub = p.add_subparsers(dest="action", required=True, metavar="command")
    common = argparse.ArgumentParser(add_help=False)        # the same two, also after the command
    common.add_argument("--root", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    common.add_argument("--notebook", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    def add(name, run, about):
        s = sub.add_parser(name, help=about, description=about, parents=[common])
        s.set_defaults(run=run)
        return s

    s = add("init", cmd_init, "create a notebook, and the notes file if it does not exist")
    s.add_argument("--document", required=True, help="Markdown file with the notes")
    s.add_argument("--source", default="", help="folder with the course material, one folder per module")
    s.add_argument("--modules", type=int, default=0, help="how many modules the course has")
    s.add_argument("--name", help="short name (default: taken from the file)")
    s.add_argument("--course", help="title of the course")
    s.add_argument("--language", default="en", help="language of the notes: en or es")
    s.add_argument("--bom", action=argparse.BooleanOptionalAction, default=None, help="keep a UTF-8 BOM (default: as the file is)")
    s.add_argument("--newline", choices=["lf", "crlf"], help="line endings (default: as the file is)")
    s = add("status", cmd_status, "state of every module and what to do next")
    s.add_argument("--json", action="store_true")
    s = add("sources", cmd_sources, "files of the material of a module, and where your writeups start")
    s.add_argument("module", type=int)
    s.add_argument("--json", action="store_true")
    s = add("coverage", cmd_coverage, "start or complete the coverage table of a module")
    s.add_argument("module", type=int)
    s = add("legend", cmd_legend, "rows for the placeholders that are used and not defined")
    s.add_argument("--all", action="store_true", help="the whole base legend")
    s = add("check", cmd_check, "run every check")
    s.add_argument("modules", type=int, nargs="*", help="only these modules (default: all)")
    s.add_argument("--json", action="store_true")
    s.add_argument("--limit", type=int, default=40, help="findings to print, 0 for all (default: 40)")
    s.add_argument("--summary", action="store_true", help="only how many are left in each module")
    s = add("words", cmd_words, "words nobody has sorted yet: ordinary, or a name from the lab")
    s.add_argument("module", type=int, nargs="?")
    s.add_argument("--ok", nargs="+", metavar="WORD", help="ordinary words")
    s.add_argument("--lab", nargs="+", metavar="NAME", help="names from the lab: they may not appear in the notes")
    s.add_argument("--file", help='the same from a file: {"ok": [...], "lab": [...]}')
    s.add_argument("--trust", metavar="1-15", help="take every word of these modules as ordinary")
    s.add_argument("--json", action="store_true")
    s.add_argument("--limit", type=int, default=0)
    add("backup", cmd_backup, "copy the notes and check that the copy is identical")
    s = add("compare", cmd_compare, "technical content lost or added since a backup")
    s.add_argument("module", type=int, nargs="?")
    s.add_argument("--backup", help="file to compare with (default: the latest backup)")
    s.add_argument("--json", action="store_true")
    s = add("placeholders", cmd_placeholders, "list every placeholder, rename them, or prove that only placeholders changed")
    s.add_argument("what", choices=["inventory", "plan", "apply", "compare"])
    s.add_argument("--map", help='changes for plan, which writes nothing, and apply: {"OLD": "NEW", "TARGET": {"RHOST": [22, 23], "TARGET_USER": "rest"}}')
    s.add_argument("--backup")
    s.add_argument("--output")
    s.add_argument("--limit", type=int, default=40)
    s = add("review", cmd_review, "record what the reviewer found in a module")
    s.add_argument("module", type=int)
    s.add_argument("--file", required=True)
    s = add("evidence", cmd_evidence, "note that a command was checked against documentation")
    s.add_argument("command")
    s.add_argument("--source", required=True, help="address or manual page")
    s.add_argument("--lang", default="bash", help="bash, cmd or powershell")
    s = add("accept", cmd_accept, "keep a finding on purpose, with a reason")
    s.add_argument("ids", nargs="+")
    s.add_argument("--reason", required=True)
    s = add("close", cmd_close, "close a module if everything passes")
    s.add_argument("module", type=int)
    s.add_argument("--without-audit", metavar="REASON", help="protect it as it is. The report says it was not audited")
    s = add("reopen", cmd_reopen, "open a closed module again")
    s.add_argument("module", type=int)
    s.add_argument("--reason", required=True)
    s = add("report", cmd_report, "write the report as a single HTML file")
    s.add_argument("--language", choices=["en", "es"], help="language of the report (default: the one of the notes)")
    s.add_argument("--output")
    s = add("tools", cmd_tools, "tools used in the notes, for collect_help.py")
    s.add_argument("--output")
    add("guard", cmd_guard, "used by the hook: stops edits to closed modules")
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    a = parser().parse_args(argv)
    try:
        return a.run(a) or 0
    except MisfireError as e:
        print(f"misfire: {e}", file=sys.stderr)
        return 2
