"""Read a notebook: one Markdown file with all the modules of a course.

Nothing here writes to the notes. The parser keeps line numbers, because every finding
has to point at the exact line.
"""
import bisect
import hashlib
import re

MODULE = re.compile(r"^>\s*(?:\*\*)?M[oó]d(?:ulo|ule)\s+(\d+)\s*/\s*(\d+)\b\s*(?:[—–:-]\s*(.*))?", re.I)
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE = re.compile(r"^(\s*(?:>\s*)*)(`{3,}|~{3,})\s*([^`]*)$")
PLACEHOLDER = re.compile(r"<([^\W\d_][\w.-]*(?: [\w.-]+)*)>")
NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")
SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")


class Fence:
    def __init__(self, start, lang, marker, indent):
        self.start, self.end, self.lang, self.marker, self.indent = start, None, lang, marker, indent


class Module:
    def __init__(self, number, total, title, start):
        self.number, self.total, self.title, self.start, self.end = number, total, title, start, None


class Entry:
    """One row of a placeholder legend."""
    def __init__(self, name, scope, line, meaning, fmt, example):
        self.name, self.scope, self.line = name, scope, line
        self.meaning, self.format, self.example = meaning, fmt, example


def split_row(line):
    r"""Cells of a table row. A pipe written as \| or inside a code span with \| is text."""
    body = line.strip()
    body = body[1:] if body.startswith("|") else body
    body = body[:-1] if body.endswith("|") and not body.endswith("\\|") else body
    return [c.strip() for c in re.split(r"(?<!\\)\|", body)]


class Document:
    def __init__(self, data):
        if isinstance(data, str):
            data = data.encode("utf-8")
        self.bom = data.startswith(b"\xef\xbb\xbf")
        self.bytes = len(data)
        self.sha256 = hashlib.sha256(data).hexdigest()
        self.text = data.decode("utf-8", "replace")
        if self.bom:
            self.text = self.text[1:]
        self.crlf = self.text.count("\r\n")
        self.lf = self.text.count("\n") - self.crlf
        self.lines = self.text.replace("\r\n", "\n").split("\n")
        self.fences, self.headings, self.modules, self.legend = [], [], [], []
        self.kind = [""] * (len(self.lines) + 1)        # 1-based: code, fence, table, heading, text
        self._scan()

    @classmethod
    def load(cls, path):
        with open(path, "rb") as f:
            return cls(f.read())

    def line(self, n):
        return self.lines[n - 1]

    def _scan(self):
        current = None
        for n, line in enumerate(self.lines, 1):
            m = FENCE.match(line)
            if current is None and m:
                current = Fence(n, m.group(3).strip().split(" ")[0].lower(), m.group(2), len(m.group(1)))
                self.fences.append(current)
                self.kind[n] = "fence"
            elif current is not None:
                closes = m and m.group(2)[0] == current.marker[0] and len(m.group(2)) >= len(current.marker) and not m.group(3).strip()
                self.kind[n] = "fence" if closes else "code"
                if closes:
                    current.end, current = n, None
            else:
                h = HEADING.match(line)
                if h:
                    self.headings.append((n, len(h.group(1)), h.group(2)))
                    self.kind[n] = "heading"
                elif line.lstrip().startswith("|"):
                    self.kind[n] = "table"
                else:
                    self.kind[n] = "text" if line.strip() else ""
        self._heading_lines, self._trails = [h[0] for h in self.headings], {}
        self._find_modules()
        self._find_legend()

    def _find_modules(self):
        for n, line in enumerate(self.lines, 1):
            if self.kind[n] != "text":
                continue
            m = MODULE.match(line)
            if not m:
                continue
            start, title = n, (m.group(3) or "").strip(" *")
            for back in range(n - 1, max(0, n - 8), -1):    # the module's own title sits just above
                if self.kind[back] == "heading":
                    start, title = back, HEADING.match(self.line(back)).group(2)
                    break
                if self.line(back).strip() not in ("", "---"):
                    break
            self.modules.append(Module(int(m.group(1)), int(m.group(2)), title, start))
        for this, following in zip(self.modules, self.modules[1:] + [None]):
            end = following.start - 1 if following else len(self.lines)
            while end > this.start and self.line(end).strip() in ("", "---"):
                end -= 1                                    # so adding a module never changes the previous one
            this.end = end

    def _find_legend(self):
        n = 1
        while n <= len(self.lines):
            if self.kind[n] == "table" and re.search(r"placeholder", split_row(self.line(n))[0], re.I):
                head = [c.lower() for c in split_row(self.line(n))]
                fmt = next((i for i, c in enumerate(head) if c.startswith("format")), None)
                example = next((i for i, c in enumerate(head) if re.match(r"(fictitious |made-up )?e(jemplo|xample)", c)), None)
                scope = self.module_at(n)
                self.kind[n] = "legend"
                if n < len(self.lines) and self.kind[n + 1] == "table":
                    self.kind[n + 1] = "legend"
                n += 2
                while n <= len(self.lines) and self.kind[n] == "table":
                    cells = split_row(self.line(n))
                    found = PLACEHOLDER.search(cells[0])
                    if found:
                        cell = lambda i: cells[i].strip("` ") if i is not None and i < len(cells) else ""
                        self.legend.append(Entry(found.group(1), scope, n, cell(1), cell(fmt), cell(example)))
                    self.kind[n] = "legend"
                    n += 1
            else:
                n += 1

    def module_at(self, n):
        i = bisect.bisect_right([m.start for m in self.modules], n) - 1
        return self.modules[i].number if i >= 0 and n <= self.modules[i].end else 0

    def module(self, number):
        return next((m for m in self.modules if m.number == number), None)

    def module_text(self, module):
        return "\n".join(line.rstrip() for line in self.lines[module.start - 1:module.end])

    def module_hash(self, module):
        """Fingerprint of a module. Line endings and trailing spaces do not count."""
        return hashlib.sha256(self.module_text(module).encode("utf-8")).hexdigest()

    def section_of(self, n):
        """Headings above a line, from the nearest up to its top level: [(line, text)]"""
        last = bisect.bisect_right(self._heading_lines, n) - 1
        if last not in self._trails:
            trail, level, i = [], 7, last
            while i >= 0 and level > 2:
                line, depth, text = self.headings[i]
                if depth < level:
                    trail.append((line, text))
                    level = depth
                i -= 1
            self._trails[last] = trail
        return self._trails[last]

    def spans(self, n):
        """Inline code of a line, with its column."""
        return [(m.start(2) + 1, m.group(2)) for m in SPAN.finditer(self.line(n))]

    def placeholders(self):
        """Every <NAME> in the notes: (line, column, name, where)."""
        for n, line in enumerate(self.lines, 1):
            if self.kind[n] in ("", "legend"):
                continue
            if self.kind[n] == "code":
                for m in PLACEHOLDER.finditer(line):
                    yield n, m.start() + 1, m.group(1), "code"
            else:
                for col, span in self.spans(n):
                    for m in PLACEHOLDER.finditer(span):
                        yield n, col + m.start(), m.group(1), "inline"
