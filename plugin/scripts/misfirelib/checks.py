"""The checks. Each one looks at the notes and returns findings; none of them writes anything.

These are the checks a program can do better than a language model: they never get tired, never
skip a line and give the same answer twice. What needs judgement is left to the reviewer agent.
"""
import collections
import hashlib
import ipaddress
import os
import re

from . import rename, shell, text, words
from .document import MODULE, NAME, PLACEHOLDER, split_row
from .helpdb import HelpDB, read_json, signature
from .notebook import MisfireError
from .sources import ROLES, STATUS, Material, read_coverage

BLOCKING = ("S1", "S2", "S3")
CJK = re.compile("[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef\u3040-\u30ff\uac00-\ud7af]")
MOJIBAKE = re.compile("Ã[\u0080-\u00bf]|Â[\u00a0-\u00bf]|â€|ï¿½|Ã\u0192")
CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
ZERO_WIDTH = re.compile("[\u200b-\u200f\u2060\u202a-\u202e\u00ad]")
QUOTES = re.compile("[\u201c\u201d\u2018\u2019\u201e\u00ab\u00bb]")
IPV4 = re.compile(r"(?<![\d.\w-])(?:\d{1,3}\.){3}\d{1,3}(?![\d.]|\w)")
SID = re.compile(r"S-1-5-21-\d{6,}-\d{6,}-\d{6,}(?:-\d+)?")
HASH = re.compile(r"(?<![0-9A-Za-z])(?:[0-9a-fA-F]{32}|[0-9a-fA-F]{40}|[0-9a-fA-F]{64})(?![0-9A-Za-z])")
DOMAIN = re.compile(r"(?<![\w/.~-])[A-Za-z][\w-]*(?:\.[\w-]+)*\.(?:local|htb|lab|corp|internal|lan|intranet|thm|vl)\b(?![\w./-]*\.(?:md|py|ps1|txt|conf))", re.I)
MAIL = re.compile(r"(?<![\w<>./-])[\w.+-]+@[A-Za-z][\w-]*(?:\.[\w-]+)+")
MACHINE = re.compile(r"(?<![\w<./$-])(?:DC|SRV|WS|MS|SQL|EXCH|EXCHG|FILE|WEB|APP|RDS|CLIENT|SERVER|HOST|LAB)-?0?\d{1,2}(?![\w>-])")
FLAG = re.compile(r"\b(?:HTB|THM|FLAG|CTF|picoCTF|DUCTF|proof)\{[^}\n<>]{3,}\}", re.I)
EXERCISE = re.compile(r"^\W*(?:question|pregunta|hint|pista)\s*\d*\s*:|\b(?:user|root|flag|proof)\.txt\b|^\W*(?:flag|answer|respuesta)\s*:\s*\S", re.I)
KNOWN_HASH = {"aad3b435b51404eeaad3b435b51404ee", "31d6cfe0d16ae931b73c59d7e0c089c0", "d41d8cd98f00b204e9800998ecf8427e"}
FREE_IP = {"127.0.0.1", "0.0.0.0", "255.255.255.255", "169.254.169.254", "8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1", "9.9.9.9"}
NOT_PLACEHOLDER = {"SNIP", "RFC822", "SKI", "SHA1-PUKEY", "EOF", "BR"}
TAGS = set("a b body br div em form h1 h2 h3 h4 head hr html i iframe img input li ol p pre script span strong svg td th tr ul xml".split())
MARKUP = {"html", "xml", "svg", "php", "jsp", "aspx", "js", "javascript", "jsx", "vue", "xslt"}  # here any <word> is a tag
LABEL = re.compile(r"sin verificar|unverified|not verified", re.I)


class Finding:
    def __init__(self, code, line, module, excerpt, values=None, near=(), severity=None):
        self.code, self.line, self.module = code, line, module
        self.group, self.severity = text.CHECKS[code][:2]
        self.severity = severity or self.severity
        self.excerpt = " ".join(excerpt.split())[:240]
        self.values, self.near, self.accepted = values or {}, list(near), None
        key = f"{code}|{module}|{self.excerpt}|{sorted(self.values.items()) if code in ('undefined', 'gap') else ''}"
        self.id = hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]

    def message(self, lang):
        values = {k: v[lang] if isinstance(v, dict) else v for k, v in self.values.items()}
        said = text.message(self.code, lang, values)
        if self.near:
            said += f" {text.word('use instead' if self.code in ('retired', 'module-removed') else 'did you mean', lang)}: " + ", ".join(f"`{n}`" for n in self.near[:4]) + "."
        return said

    def as_dict(self, lang):
        return {"id": self.id, "severity": self.severity, "group": self.group, "check": self.code, "module": self.module, "line": self.line,
                "message": self.message(lang), "excerpt": self.excerpt, "accepted": self.accepted}


def plural(low, high):
    number = str(low) if low == high else f"{low}+" if high > 90 else f"{low}-{high}"
    return {"en": f"{number} argument{'' if low == high == 1 else 's'}", "es": f"{number} argumento{'' if low == high == 1 else 's'}"}


def both(key, **values):
    return {"en": text.word(key, "en", **values), "es": text.word(key, "es", **values)}


class Checker:
    def __init__(self, notebook):
        self.nb, self.doc, self.config = notebook, notebook.doc, notebook.config
        folder = os.path.join(notebook.root, ".misfire", "help")
        self.db = HelpDB(folder)
        self.known = words.vocabulary(self.db)
        for p in self.config["prefer"]:
            self.known.update(t.lower() for t in [p["use"]] + p["instead_of"])
        sorted_words = notebook.words()
        self.lab = words.lab_pattern(sorted_words["lab"])
        self.known_here = self.known | {w.lower() for w in sorted_words["ok"]} | {w.lower() for w in sorted_words["lab"]}
        self.commands = shell.commands_in(self.doc, self.db.named)
        self.findings, self._proofs, self._evidence = [], {}, {}
        self.closing_tags = set(re.findall(r"</([\w.-]+)>", self.doc.text))
        self.markup = {n for f in self.doc.fences if f.lang in MARKUP for n in range(f.start, (f.end or len(self.doc.lines)) + 1)}
        self.risky = [(re.compile(r["match"], re.I), r) for r in read_json("risky.json")]

    def add(self, code, line, excerpt=None, near=(), module=None, severity=None, **values):
        module = self.doc.module_at(line) if module is None else module
        self.findings.append(Finding(code, line, module, self.doc.line(line) if excerpt is None else excerpt, values, near, severity))

    def run(self, only=None):
        """All the checks. only: module numbers to report (the introduction, 0, always counts)."""
        for check in (self.format, self.characters, self.numbering, self.placeholders, self.filled, self.names, self.command_options, self.coverage, self.closed):
            check()
        self.evidence()
        accepted = self.nb.accepted()
        for f in self.findings:
            f.accepted = accepted.get(f.id, {}).get("reason")
        wanted = None if only is None else set(only) | {0}
        order = {"S1": 0, "S2": 1, "S3": 2, "S4": 3}
        self.findings = sorted((f for f in self.findings if wanted is None or f.module in wanted or f.group == "closed"),
                               key=lambda f: (order[f.severity], f.line, f.code))
        return self.findings

    # format and encoding

    def format(self):
        doc, rules = self.doc, self.config["format"]
        if doc.bom != rules["bom"]:
            self.add("bom", 1, is_or_not=both("saved" if doc.bom else "not saved"))
        wrong = doc.lf if rules["newline"] == "crlf" else doc.crlf
        if wrong:
            self.add("newline", 1, "", n=wrong, want=rules["newline"].upper())
        for f in doc.fences:
            if f.end is None:
                self.add("fence-open", f.start)
            if not f.lang:
                self.add("fence-language", f.start)
        before = 0
        for n, level, _ in doc.headings:
            if before and level > before + 1:
                self.add("heading", n, before=before, after=level)
            before = level
        self._tables()
        long_lines = collections.defaultdict(list)
        for n, line in enumerate(doc.lines, 1):
            if line != line.rstrip() or "\t" in line:
                self.add("spaces", n)
            if doc.kind[n] in ("text", "table"):
                bare = re.sub(r"(`+).+?\1", "", line)
                if re.search(r"\[[^\]]*\]\(\s*\)|(?<!!)\[\s*\]\([^)]+\)", bare):
                    self.add("empty-link", n)
            if doc.kind[n] == "text" and len(line) > rules["long_line"]:
                long_lines[doc.module_at(n)].append(n)
        for module, lines in long_lines.items():
            self.add("long-line", lines[0], n=len(lines), limit=rules["long_line"], module=module)
        if rules["one_line_commands"]:
            for c in self.commands:
                if c.joined:
                    self.add("split-command", c.line, c.raw)

    def _tables(self):
        doc, n = self.doc, 1
        while n < len(doc.lines):
            if doc.kind[n] in ("table", "legend") and n + 1 <= len(doc.lines) and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", doc.line(n + 1)):
                want = len(split_row(doc.line(n)))
                n += 1
                while n <= len(doc.lines) and doc.line(n).lstrip().startswith("|"):
                    got = len(split_row(doc.line(n)))
                    if got != want:
                        self.add("table", n, got=got, want=want)
                    n += 1
            n += 1

    def characters(self):
        for n, line in enumerate(self.doc.lines, 1):
            if line.isascii():
                if CONTROL.search(line):
                    self.add("bad-character", n, what=both("control"))
                continue
            for pattern, what in ((CJK, "cjk"), (MOJIBAKE, "mojibake"), (CONTROL, "control")):
                if pattern.search(line):
                    self.add("bad-character", n, what=both(what))
            if "\ufffd" in line:
                self.add("bad-character", n, what=both("replacement"))
            if "\ufeff" in line:
                self.add("bad-character", n, what=both("bom-inside"))
            code = line if self.doc.kind[n] == "code" else " ".join(s for _, s in self.doc.spans(n))
            fence = self.doc.kind[n] == "code" and next((f for f in self.doc.fences if f.start < n and (f.end is None or n < f.end)), None)
            if fence and fence.lang not in shell.CODE:
                code = ""
            body = re.sub(r"(^|\s)#.*$", "", code)
            for pattern, what in ((re.compile("\u00a0"), "nbsp"), (ZERO_WIDTH, "zero-width"), (QUOTES, "quotes"), (re.compile(r"(?:^|\s)[–—][A-Za-z]"), "dash")):
                if pattern.search(body):
                    self.add("code-character", n, what=both(what))
            if ZERO_WIDTH.search(line) and not ZERO_WIDTH.search(body):
                self.add("bad-character", n, what=both("zero-width"))

    def numbering(self):
        numbers = [m.number for m in self.doc.modules]
        want = self.config["modules"]
        for m in self.doc.modules:
            if want and m.total != want:
                self.add("numbering", m.start, what=both("wrong total", n=m.number, got=m.total, want=want))
            if numbers.count(m.number) > 1 and numbers.index(m.number) != self.doc.modules.index(m):
                self.add("numbering", m.start, what=both("repeated number", n=m.number))
        for n in range(1, max(numbers or [0])):
            if n not in numbers:
                self.add("numbering", 1, "", severity="S4", what=both("missing number", n=n))

    # placeholders

    def _is_placeholder(self, name, line):
        if name in NOT_PLACEHOLDER or name in TAGS or name in self.closing_tags or "..." in name or (line in self.markup and not NAME.match(name)):
            return False
        return not (len(name) <= 2 and "X509:" in self.doc.line(line))

    def placeholders(self):
        legend, seen = collections.defaultdict(list), {}
        for e in self.doc.legend:
            legend[e.name].append(e)
        used = collections.Counter()
        for n, _, name, _ in self.doc.placeholders():
            if not self._is_placeholder(name, n):
                continue
            used[name] += 1
            module = self.doc.module_at(n)
            if (name, module) in seen:
                continue
            seen[name, module] = n
            if not NAME.match(name):
                self.add("name-style", n, name=name)
            elif name not in legend or (module and not any(e.scope in (0, module) for e in legend[name])):
                self.add("undefined", n, name=name)
        for name, entries in legend.items():
            for e in entries[1:]:
                self.add("defined-twice", e.line, name=name, other=entries[0].line)
            if not NAME.match(name):
                self.add("name-style", entries[0].line, name=name)
            if entries[0].example.strip("—-? ") == "":
                self.add("no-example", entries[0].line, name=name)
        idle = [name for name in legend if not used[name]]
        if idle and len(self.doc.modules) >= self.nb.total():    # while there are modules to write, they may still be needed
            self.add("unused", legend[idle[0]][0].line, "", n=len(idle), names=", ".join(f"<{name}>" for name in idle))
        for n, _, name in rename.bare(self.doc):
            self.add("bare", n, name=name)

    def filled(self):
        """Fill every command with the examples of the legend, as text, and look at the result."""
        examples = {(e.name, e.scope): e.example for e in self.doc.legend if e.example}
        for n, line in enumerate(self.doc.lines, 1):
            if self.doc.kind[n] != "code" or "<" not in line:
                continue
            module = self.doc.module_at(n)
            get = lambda m: examples.get((m.group(1), module)) or examples.get((m.group(1), 0)) or m.group()
            full = PLACEHOLDER.sub(get, line)
            if full == line:
                continue
            why = None
            if re.search(r"\bDC=\s*DC=", full, re.I) and not re.search(r"\bDC=\s*DC=", line, re.I):
                why = "repeated-dc"
            elif re.search(r"(?<![\w.-])((?:[\w-]+\.)*[\w-]+\.example)\.\1\b", full, re.I):
                why = "repeated-domain"
            elif re.search(r"[a-z]\.\.[a-z]|\w@@\w", full, re.I) and not re.search(r"[a-z>]\.\.[a-z<]|\w@@\w", line, re.I):
                why = "double-dot"
            if why:
                self.add("badly-filled", n, result=" ".join(full.split())[:140], why=both(why))

    # names from the lab

    def names(self):
        course = self.config["course"].lower()
        titles = {n for n, level, _ in self.doc.headings if level == 1} | {n for m in self.doc.modules for n in range(m.start, m.start + 6) if MODULE.match(self.doc.line(n))}
        for n, line in enumerate(self.doc.lines, 1):
            kind = self.doc.kind[n]
            if not line.strip() or kind in ("fence",):
                continue
            if self.lab:
                title = course if n in titles else ""       # a course can be called like its lab
                for m in {m.group().lower(): m for m in self.lab.finditer(line)}.values():
                    if m.group().lower() not in title:
                        self.add("lab-name", n, name=m.group())
            if kind == "legend":
                self._legend_example(n, line)
                continue
            clean = words.URL.sub(" ", line)
            for pattern, what in ((IPV4, "address"), (SID, "sid"), (HASH, "hash"), (DOMAIN, "domain"), (MAIL, "mail"), (MACHINE, "machine")):
                for m in pattern.finditer(clean):
                    if self._is_lab(what, m.group()):
                        self.add("lab-address", n, what=both(what), near=[m.group()])
            if FLAG.search(line) or (EXERCISE.search(line) and kind != "heading"):
                self.add("lab-exercise", n)
        for module in [0] + [m.number for m in self.doc.modules]:
            fresh = [w for w, e in words.inventory(self.doc, self.known_here, module or None).items() if e["module"] == module]
            if fresh:
                m = self.doc.module(module)
                self.add("new-words", m.start if m else 1, " ".join(fresh[:12]), n=len(fresh), module=module)

    @staticmethod
    def _is_lab(what, value):
        if what == "address":
            try:
                ip = ipaddress.ip_address(value)
            except ValueError:
                return False
            return value not in FREE_IP and not value.startswith(("127.", "255.", "0.")) and not ip.is_multicast
        if what == "hash":
            return value.lower() not in KNOWN_HASH and len(set(value.lower())) > 2
        if what in ("domain", "mail"):
            return not re.search(r"\.example$|example\.(com|org|net)$|github\.com$|^git@|noreply|/\.local", value, re.I)
        return True

    def _legend_example(self, n, line):
        for m in IPV4.finditer(line):
            try:
                ip = ipaddress.ip_address(m.group())
            except ValueError:
                continue
            free = any(ip in ipaddress.ip_network(net) for net in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24"))
            if not free and m.group() not in FREE_IP and not m.group().startswith("255."):
                self.add("lab-address", n, what=both("address"), near=[m.group()])

    # commands

    def in_annex(self, line):
        marks = self.config["annex"]
        row = self.doc.line(line) if self.doc.kind[line] == "table" else ""
        titles = [title for _, title in self.doc.section_of(line)] + [row]
        return any(mark in title.lower() for title in titles for mark in marks)

    def command_options(self):
        instead = {t.lower(): p["use"] for p in self.config["prefer"] for t in p["instead_of"]}
        for c in self.commands:
            result = self.db.check(c)
            for p in result.problems:
                if p.kind == "arguments":
                    got, low, high = p.what
                    self.add("arguments", c.line, c.raw, tool=result.tool, got=got, want=plural(low, high))
                else:
                    self.add(p.kind, c.line, c.raw, p.near, tool=result.tool, what=p.what)
            if c.lang in shell.BASH and c.where == "block":
                for option, value in c.options():
                    if re.match(r"^--?(p|pass|password|new-?pass\w*)$", option, re.I) and re.match(r"^\$\w+$", value or "") and self._bare(c, value):
                        self.add("unquoted", c.line, c.raw, what=value)
            for pattern, rule in self.risky:
                if pattern.search(c.raw) and not self._explained(c.line, rule.get("unless")):
                    self.add("risky", c.line, c.raw, severity=rule.get("severity"), why={"en": rule["en"], "es": rule["es"]})
                    break
            raw = [w.lower() for w in re.findall(r"[\w-]+", c.raw)[:3]]
            for word in {c.tool.lower(), raw[0] if raw else ""} & set(instead):
                if not self.in_annex(c.line):
                    self.add("alternative", c.line, c.raw, tool=word, use=instead[word])

    def _explained(self, line, words):
        """Do the notes say right there when it is safe? "# Clean-up, if the account had no SPN" """
        near = [self.doc.line(n) for n in range(max(1, line - 2), line + 1)]
        return bool(words) and any(re.search(words, m.group(1), re.I) for m in (re.search(r"(?:^|\s)(#.*)$", row) for row in near) if m)

    @staticmethod
    def _bare(c, value):
        return any(t.text == value and not t.quoted for t in c.args)

    # evidence: what backs each command

    def sign(self, c):
        return signature(c, self.db)

    def proofs(self, module):
        """What the course material shows about each kind of command."""
        if module not in self._proofs:
            try:
                self._proofs[module] = Material(self.nb, module).proofs(self.sign) if module else {}
            except MisfireError:
                self._proofs[module] = {}
        return self._proofs[module]

    def _labelled(self, c, fence):
        """Is there an 'unverified' label for this command: in its block, right after or before it, or under a heading above it?"""
        doc = self.doc

        def near(start, step, count):
            for n in range(start, start + step * count, step):
                if not 1 <= n <= len(doc.lines) or doc.kind[n] in ("heading", "fence"):
                    return False                            # it belongs to something else
                if LABEL.search(doc.line(n)):
                    return True
            return False

        if LABEL.search(doc.line(c.line)):
            return True
        if fence:
            end = fence.end or c.line
            if any(LABEL.search(doc.line(n)) for n in range(fence.start, end + 1)) or near(end + 1, 1, 3) or near(fence.start - 1, -1, 2):
                return True
        module = doc.module(c.module)
        return any(near(start + 1, 1, 7) for start in [line for line, _ in doc.section_of(c.line)] + ([module.start] if module else []))

    def backing(self, c, fence=None):
        """help, ran, docs, shown, labelled, system or none; None when it is not really a command."""
        result = self.db.check(c)
        if result.status in ("ok", "system"):
            return "help" if result.status == "ok" else "system"
        if result.status == "unknown" and not (c.options() or re.search(r"[<\\/.:=]", " ".join(t.text for t in c.args)) or re.search(r"\.\w+$", c.tool) or c.is_cmdlet):
            return None
        sign = self.sign(c)
        proof = self.proofs(c.module).get(sign, ("", "", 0))[0]
        if proof == "ran" or sign in self.nb.evidence():
            return "ran" if proof == "ran" else "docs"
        if self._labelled(c, fence):
            return "labelled"
        return "shown" if proof == "shown" else "none"

    def evidence(self):
        self._evidence = collections.defaultdict(collections.Counter)
        reported = set()
        fences = self.doc.fences
        i = 0
        for c in self.commands:
            if c.where != "block":
                continue
            while i < len(fences) and (fences[i].end or 10 ** 9) < c.line:
                i += 1
            fence = fences[i] if i < len(fences) and fences[i].start < c.line else None
            backing = self.backing(c, fence)
            if backing is None:
                continue
            self._evidence[c.module][backing] += 1
            sign = (c.module, self.sign(c))
            if backing == "none" and sign not in reported and self.db.check(c).status != "problem":
                reported.add(sign)
                self.add("unverified", c.line, c.raw)
        return self._evidence

    # coverage of the material

    def coverage(self):
        if not self.config["source"]["root"]:
            return
        for m in self.doc.modules:
            closed = self.nb.state()["closed"].get(str(m.number), {})
            if closed and not closed.get("audited", True):
                continue
            rows = read_coverage(self.nb.path("coverage", f"{m.number:02d}.csv"))
            if rows is None:
                self.add("no-coverage", m.start, "", n=m.number, module=m.number)
                continue
            try:
                material = Material(self.nb, m.number)
                for s in material.files():
                    if not any(r["file"].replace("\\", "/").endswith(s.name) for r in rows):
                        self.add("not-covered", m.start, s.name, file=s.name, module=m.number)
            except MisfireError as e:
                self.add("bad-row", m.start, str(e), row="-", what=str(e), module=m.number)
            titles = {t.lower() for n, _, t in self.doc.headings if m.start <= n <= m.end}
            for i, r in enumerate(rows, 2):
                status = r["status"].lower()
                about = f"{r['file']} {r['heading']} {r['note']}".strip()
                if status not in STATUS:
                    self.add("bad-row", m.start, about, row=i, what=both("unknown status", v=r["status"]), module=m.number)
                elif status == "gap":
                    self.add("gap", m.start, about, what=about, module=m.number)
                elif status == "pending":
                    self.add("bad-row", m.start, about, row=i, what=both("still pending"), module=m.number)
                if r["role"] and r["role"].lower() not in ROLES:
                    self.add("bad-row", m.start, about, row=i, what=both("unknown role", v=r["role"]), module=m.number)
                if r["target"] and status in ("integrated", "adapted") and not any(r["target"].lower().strip("# ") in t for t in titles):
                    self.add("bad-row", m.start, about, row=i, what=both("no such heading", v=r["target"]), module=m.number)

    def closed(self):
        state = self.nb.state()
        for number in self.nb.changed_closed(self.doc, state):
            m = self.doc.module(number)
            self.add("closed-changed", m.start if m else 1, "", n=number, at=state["closed"][str(number)]["at"], module=number)

    # gates

    def gates(self, number):
        """What has to be right before a module can be closed: name -> (state, how many)."""
        mine = [f for f in self.findings if f.module in (number, 0) and not f.accepted]
        result = collections.OrderedDict()
        for group in ("format", "placeholders", "names", "commands", "evidence", "coverage"):
            bad = [f for f in mine if f.group == group and (f.severity in BLOCKING or f.code == "new-words")]
            result[group] = ("failed" if bad else "passed", len(bad))
        if not self.config["source"]["root"]:
            result["coverage"] = ("waiting", 0)
        review = self.nb.review(number)
        module = self.doc.module(number)
        if not review or not module or review.get("text") != self.doc.module_hash(module):
            result["review"] = ("waiting", 0)
        else:
            open_ones = [f for f in review["findings"] if f["status"] == "open" and f["severity"] in ("S1", "S2")]
            result["review"] = ("failed" if open_ones else "passed", len(open_ones))
        others = [f for f in self.findings if f.group == "closed" and f.module != number]
        result["closed"] = ("failed" if others else "passed", len(others))
        return result
