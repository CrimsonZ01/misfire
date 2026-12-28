"""The report: one HTML file that works offline and loads nothing from anywhere.

Notes are untrusted text. They travel inside a JSON block with every < escaped, the page writes
them as text, and its security policy only allows the exact style and script written here.
"""
import base64
import collections
import datetime
import hashlib
import html
import json
import os

from . import text
from .checks import Checker

ASSETS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets"))
KINDS = ["ran", "help", "docs", "labelled", "none", "shown", "broken", "system"]
NAMES = {
    "ran": ("run by you, with output", "ejecutado por ti, con salida"), "help": ("matches the tool's own help", "coincide con la ayuda de la herramienta"),
    "docs": ("checked against documentation", "contrastado con documentación"), "labelled": ("unverified, and the notes say so", "sin verificar, y los apuntes lo dicen"),
    "none": ("nothing behind it", "nada lo respalda"), "shown": ("only seen in the course", "solo aparece en el curso"),
    "broken": ("would fail or do damage", "fallaría o haría daño"), "system": ("system command, not checked", "orden del sistema, no se comprueba"),
}
SAY = {
    "strip": ("Every command in the notes, in order", "Todos los comandos de los apuntes, en orden"),
    "gates": ("What each module still needs", "Qué le falta a cada módulo"), "findings": ("Findings", "Avisos"), "kept": ("Kept on purpose", "Aceptados a propósito"),
    "limitsTitle": ("What this report cannot tell you", "Lo que este informe no puede decirte"),
    "limits": ("A command that matches the help of its tool can still be the wrong one for the situation. Nothing here was run. Only a lab proves that a command works.",
               "Un comando que coincide con la ayuda de su herramienta puede seguir siendo el equivocado para la situación. Aquí no se ha ejecutado nada. Solo un laboratorio demuestra que un comando funciona."),
    "empty": ("No findings match these filters.", "Ningún aviso coincide con estos filtros."), "line": ("Line", "Línea"), "module": ("Module", "Módulo"),
    "all": ("All", "Todos"), "anyModule": ("Any module", "Cualquier módulo"), "search": ("Search a command or a word", "Busca un comando o una palabra"),
    "because": ("Reason", "Motivo"), "passed": ("Passed", "Bien"), "failed": ("Open", "Pendiente"), "waiting": ("Not done yet", "Sin hacer"),
    "S1": ("Does damage or is false", "Hace daño o es falso"), "S2": ("Does not work", "No funciona"), "S3": ("Format, consistency or lab data", "Formato, coherencia o datos de laboratorio"), "S4": ("Minor", "Menor"),
    "intro": ("Before module 1", "Antes del módulo 1"), "no commands": ("No commands", "Sin comandos"), "pending": ("Not written yet", "Sin redactar"),
    "not audited": ("closed, not audited", "cerrado sin auditar"),
}
GATES = {"format": ("Format", "Formato"), "placeholders": ("Place­holders", "Place­holders"), "names": ("Lab names", "Nombres de lab."), "commands": ("Commands", "Comandos"),
         "evidence": ("Evidence", "Respaldo"), "coverage": ("Coverage", "Cobertura"), "review": ("Review", "Revisión"), "closed": ("Closed ones intact", "Cerrados intactos")}


def headline(lang, closed, total, broken, doubtful):
    es = lang == "es"
    if es:
        first = f"{closed} de {total} módulos cerrados." if total != 1 else ("El módulo está cerrado." if closed else "El módulo sigue abierto.")
        second = f" {broken} comandos fallarían o harían daño." if broken > 1 else " Un comando fallaría o haría daño." if broken else " Ningún comando fallaría, que se sepa."
        lead = f"{doubtful} comandos no tienen nada que los respalde. No quiere decir que estén mal: quiere decir que nadie lo sabe todavía." if doubtful > 1 else \
            "Un comando no tiene nada que lo respalde." if doubtful else "Todos los comandos tienen algo que los respalda, o los apuntes avisan de que no."
    else:
        first = f"{closed} of {total} modules closed." if total != 1 else ("The module is closed." if closed else "The module is still open.")
        second = f" {broken} commands would fail or do damage." if broken > 1 else " One command would fail or do damage." if broken else " No command is known to fail."
        lead = f"{doubtful} commands have nothing behind them. That does not mean they are wrong. It means nobody knows yet." if doubtful > 1 else \
            "One command has nothing behind it." if doubtful else "Every command has something behind it, or the notes say that it does not."
    return first + second, lead


def collect(nb, lang=None):
    lang = lang or nb.lang
    pick = lambda pair: text.pick(pair, lang)
    checker = Checker(nb)
    findings = checker.run()
    dangerous = {f.line for f in findings if f.severity in ("S1", "S2") and f.group == "commands" and not f.accepted}
    marks, totals = collections.defaultdict(list), collections.Counter()
    fences, i = nb.doc.fences, 0
    for c in checker.commands:
        if c.where != "block":
            continue
        while i < len(fences) and (fences[i].end or 10 ** 9) < c.line:
            i += 1
        kind = checker.backing(c, fences[i] if i < len(fences) and fences[i].start < c.line else None)
        if kind is None:
            continue
        kind = "broken" if c.line in dangerous and (checker.db.check(c).problems or any(p.search(c.raw) for p, _ in checker.risky)) else kind
        marks[c.module].append([c.line, kind, c.raw[:240]])
        totals[kind] += 1
    modules, closed = [], nb.state()["closed"]
    if marks[0]:
        modules.append({"number": 0, "title": pick(SAY["intro"]), "state": "", "stateName": "", "marks": marks[0], "gates": None})
    for n in range(1, nb.total() + 1):
        m, state = nb.doc.module(n), nb.status(n)
        name = text.word(state, lang)
        if state == "closed" and not closed[str(n)].get("audited", True):
            name = pick(SAY["not audited"])
        modules.append({"number": n, "title": m.title if m else "", "state": state, "stateName": name, "marks": marks[n] if m else [],
                        "gates": list(checker.gates(n).values()) if m else None, "empty": pick(SAY["no commands"] if m else SAY["pending"])})
    for m in modules:
        count = collections.Counter(k for _, k, _ in m["marks"])
        m["summary"] = f"{m['title']}: " + ", ".join(f"{count[k]} {pick(NAMES[k])}" for k in KINDS if count[k])
    say, lead = headline(lang, sum(m["state"] == "closed" for m in modules), nb.total(), totals["broken"], totals["none"] + totals["shown"])
    stamps = sorted({s for t, s in checker.db.origin.items()})
    lines = f"{len(nb.doc.lines):,}".replace(",", "." if lang == "es" else ",")
    return {
        "lang": lang, "course": nb.config["course"] or nb.name, "date": datetime.date.today().isoformat(), "headline": say, "lead": lead,
        "kinds": [[k, pick(NAMES[k])] for k in KINDS], "totals": totals, "modules": modules, "gateNames": [pick(g) for g in GATES.values()],
        "findings": [f.as_dict(lang) for f in findings if not f.accepted], "kept": [f.as_dict(lang) for f in findings if f.accepted],
        "text": {k: pick(v) for k, v in SAY.items()},
        "facts": [[("Notes", "Apuntes")[lang == "es"], f"{os.path.basename(nb.document)}, {lines} {('lines', 'líneas')[lang == 'es']}"], ["SHA-256", nb.doc.sha256],
                  [("Options compared with", "Opciones contrastadas con")[lang == "es"], "; ".join(stamps)]],
    }


def write(nb, path, lang=None):
    data = collect(nb, lang)
    parts = {}
    for name in ("report.html", "report.css", "report.js"):
        with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
            parts[name] = f.read().strip()
    digest = lambda s: "'sha256-" + base64.b64encode(hashlib.sha256(s.encode("utf-8")).digest()).decode() + "'"
    policy = f"default-src 'none'; style-src {digest(parts['report.css'])}; script-src {digest(parts['report.js'])}; base-uri 'none'; form-action 'none'"
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    values = {"LANG": data["lang"], "TITLE": html.escape(f"Misfire: {data['course']}"), "CSP": html.escape(policy, quote=True),
              "STYLE": parts["report.css"], "SCRIPT": parts["report.js"], "DATA": payload}
    page = parts["report.html"]
    for key in ("LANG", "TITLE", "CSP", "STYLE", "SCRIPT", "DATA"):     # the notes go last: nothing replaces inside them
        page = page.replace("{{" + key + "}}", values[key], 1)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    return data
