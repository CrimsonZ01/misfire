"""Find the commands written in the notes and split them into tool, subcommands and options.

This is not a shell: nothing is ever run. It understands enough of bash, cmd and PowerShell to
know which words are options of which tool, and it treats <PLACEHOLDERS> as ordinary words.
"""
import re

BASH = {"bash", "sh", "shell", "zsh", "console", "shellsession", "terminal"}
CMD = {"cmd", "bat", "batch", "dos"}
POWERSHELL = {"powershell", "ps1", "pwsh", "posh"}
CODE = BASH | CMD | POWERSHELL

PLACE = re.compile(r"<[^\W\d_][\w.-]*(?: [\w.-]+)*>")
PROMPT = re.compile(
    r"^\s*(?:\(?[\w.-]+@[\w.-]+(?:\[[^\]]*\])?[^$#\n]{0,60}[$#]\s+"      # user@host:~$
    r"|[└╰]─+(?:\[[^\]]*\])?[$#]\s*"                                     # Kali, second line
    r"|\$\s+|PS [^>\n]{0,80}>\s*|[A-Za-z]:\\[^>\n]{0,80}>\s*)")
ROOT_PROMPT = re.compile(r"^\s*#\s+")
CMDLET = re.compile(r"^[A-Za-z]+-[A-Za-z][A-Za-z0-9]+$")
TOOL = re.compile(r"^[A-Za-z][\w.+-]*$")
VERBS = re.compile(r"(?:^|\|)\s*(?:Get|Set|New|Add|Remove|Invoke|Import|Export|Find|Start|Stop|Enter|Convert\w*|Enable|Disable|Unblock|Select|Where|Test)-[A-Z]\w+(?:\s|$)|\s-(?:OutFile|Descending)\b|\$_\.")
KEYWORDS = {"do", "then", "else", "elif", "if", "while", "until", "!", "{", "}", "done", "fi", "time", "nohup", "command",
            "exec", "&", "try", "finally"}
SKIP = {"for", "foreach", "case", "esac", "function", "in", "param", "catch", "switch", "return", "alias"}


class Token:
    __slots__ = ("text", "quoted")

    def __init__(self, text, quoted):
        self.text, self.quoted = text, quoted

    def __repr__(self):
        return repr(self.text)


class Command:
    """One command as written in the notes."""
    def __init__(self, line, lang, tool, args, raw, where="block", joined=False, partial=False):
        self.line, self.lang, self.tool, self.args, self.raw = line, lang, tool, args, raw
        self.where, self.joined, self.partial = where, joined, partial
        self.module, self.result = 0, None

    @property
    def is_cmdlet(self):
        return bool(CMDLET.match(self.tool)) and self.lang in POWERSHELL

    def options(self):
        """Option names, in the order written: [('--host', '<DC_IP>'), ('-k', None)]"""
        found = []
        for i, tok in enumerate(self.args):
            name = option_name(tok)
            if name:
                following = self.args[i + 1] if i + 1 < len(self.args) else None
                attached = re.split(r"[=:]", tok.text, maxsplit=1)
                value = attached[1] if len(attached) > 1 else following.text if following and not option_name(following) else None
                found.append((name, value))
        return found

    def words(self):
        """Plain words that are not options: (word, comes right after an option)"""
        after = False
        for tok in self.args:
            if option_name(tok):
                after = not re.search(r"[=:]", tok.text)
                continue
            yield tok.text, after or tok.quoted
            after = False


def option_name(tok):
    if tok.quoted or len(tok.text) < 2:
        return None
    m = re.match(r"^(--?[A-Za-z0-9?](?:[\w?.-]*[\w?])?|[/+][A-Za-z][\w-]*)-?(?:[=:].*)?$", tok.text, re.S)
    if not m or re.match(r"^-\d", tok.text):               # head -20, find -size -10M
        return None
    return m.group(1)


def scan(text, dialect):
    """Split a block into simple commands: [(line offset, [tokens], start, end, joined)] plus nested ones."""
    out, nested = [], []
    tokens, buf, quoted, began = [], "", False, False
    i, line, size = 0, 0, len(text)
    first_line, start, joined, heredocs = None, 0, False, []

    def end_token():
        nonlocal buf, quoted, began
        if began:
            tokens.append(Token(buf, quoted))
        buf, quoted, began = "", False, False

    def end_command(stop):
        nonlocal tokens, first_line, joined
        end_token()
        if tokens:
            out.append((first_line, tokens, start, stop, joined))
        tokens, first_line, joined = [], None, False

    def begin():
        nonlocal began, first_line, start
        if not began:
            began = True
            if first_line is None:
                first_line, start = line, i

    escape = {"bash": "\\", "powershell": "`", "cmd": "^"}[dialect]
    while i < size:
        c = text[i]
        if c == "<":
            m = PLACE.match(text, i)
            if m:
                begin()
                buf += m.group()
                i = m.end()
                continue
        if c == "\n":
            end_command(i)
            line += 1
            i += 1
            for word in heredocs:                           # jump over the contents of a here-document
                while i < size:
                    stop = text.find("\n", i)
                    stop = size if stop < 0 else stop
                    row = text[i:stop]
                    i, line = min(stop + 1, size), line + 1
                    if row.strip() == word:
                        break
            heredocs = []
            continue
        if c == escape and i + 1 < size:
            if text[i + 1] == "\n":                         # continued on the next line
                end_token()
                joined, line, i = True, line + 1, i + 2
                continue
            if dialect != "bash" or not re.match(r"[A-Za-z0-9<]", text[i + 1]):
                begin()
                buf += text[i + 1]
                i += 2
                continue
        if c == '"' or (c == "'" and dialect != "cmd"):
            whole = not began
            begin()
            j = i + 1
            while j < size and text[j] != c:
                j += 2 if text[j] == escape and c == '"' and j + 1 < size else 1
            inner = text[i + 1:j]
            line += inner.count("\n")
            buf += inner
            i = j + 1
            quoted = whole and (i >= size or text[i] in " \t\r\n;|&)}")
            continue
        if dialect != "cmd" and text.startswith("$(", i):
            j, depth = i + 2, 1
            while j < size and depth:
                depth += {"(": 1, ")": -1}.get(text[j], 0)
                j += 1
            nested.append((line, text[i + 2:j - 1]))
            begin()
            buf += "$()"
            line += text.count("\n", i, j)
            i = j
            continue
        if dialect == "bash" and c == "`":
            j = text.find("`", i + 1)
            if j > 0:
                nested.append((line, text[i + 1:j]))
                begin()
                buf += "$()"
                line += text.count("\n", i, j)
                i = j + 1
                continue
        if c in " \t\r":
            end_token()
            i += 1
            continue
        if c == "#" and dialect != "cmd" and not began:
            stop = text.find("\n", i)
            i = size if stop < 0 else stop
            continue
        if dialect == "powershell" and text.startswith("<#", i):
            stop = text.find("#>", i)
            stop = size if stop < 0 else stop + 2
            line += text.count("\n", i, stop)
            i = stop
            continue
        if c in "<>" or (c in "12&" and not began and text[i + 1:i + 2] == ">"):
            m = re.match(r"(?:[12&])?(?:<<-?|>>|>&|>|<\(|<)", text[i:])
            op = m.group() if m else c
            if op.endswith("("):                            # <(command)
                end_command(i)
                i += len(op)
                continue
            end_token()
            i += len(op)
            while i < size and text[i] in " \t":
                i += 1
            target = re.match(r"""(?:"[^"\n]*"|'[^'\n]*'|<\w+>|[^\s;|&)<>])+""", text[i:])
            if target:
                if op.startswith("<<"):
                    heredocs.append(target.group().strip("'\""))
                i += target.end()
            continue
        if c in "|;()" or (c in "{}" and dialect == "powershell") or (c == "&" and dialect != "powershell"):
            end_command(i)
            i += 1
            continue
        if c == "&" and dialect == "powershell":
            if began or tokens:
                end_command(i)
            i += 1
            continue
        begin()
        buf += c
        i += 1
    end_command(size)
    return out, nested


def drop_options(tokens, with_value):
    while tokens and tokens[0].text.startswith("-"):
        takes = tokens[0].text in with_value
        tokens = tokens[2 if takes else 1:]
    return tokens


def unwrap(tokens):
    """Remove sudo, proxychains, VAR=value and the like. Returns (tokens, nested command text)."""
    while tokens:
        t = tokens[0].text
        low = t.lower()
        if not tokens[0].quoted and re.match(r"^\w+=", t):
            tokens = tokens[1:]
        elif t.startswith("$") and len(tokens) > 2 and tokens[1].text in ("=", "+="):
            tokens = tokens[2:]
        elif low in KEYWORDS:
            tokens = tokens[1:]
        elif low == "sudo":
            tokens = drop_options(tokens[1:], ("-u", "-g", "-C", "-h", "-p", "-U", "-r", "-t"))
        elif low in ("proxychains", "proxychains4", "proxychains-ng"):
            tokens = drop_options(tokens[1:], ("-f",))
        elif low == "env":
            tokens = drop_options(tokens[1:], ("-u",))
        elif low in ("timeout", "faketime"):
            tokens = drop_options(tokens[1:], ("-s", "-k"))[1:]
        elif low == "xargs":
            tokens = drop_options(tokens[1:], ("-I", "-n", "-P", "-a", "-d", "-L"))
        elif low in ("bash", "sh", "zsh") and len(tokens) > 2 and re.match(r"^-\w*c$", tokens[1].text):
            return [], ("bash", tokens[2].text)
        elif low in ("powershell", "powershell.exe", "pwsh"):
            for i, tok in enumerate(tokens):
                if re.match(r"^-c(ommand)?$", tok.text, re.I) and i + 1 < len(tokens):
                    return [], ("powershell", " ".join(x.text for x in tokens[i + 1:]))
            return tokens, None
        elif low in ("python", "python3", "python2", "py") and len(tokens) > 1 and tokens[1].text.endswith(".py"):
            tokens = tokens[1:]
        else:
            break
    return tokens, None


def split_inner(tool, tokens):
    """find ... -exec CMD and ip netns exec NS CMD hold another command inside: (own tokens, the ones of the other)."""
    if tool == "find":
        for i, tok in enumerate(tokens):
            if tok.text == "-perm" and i + 1 < len(tokens):
                tokens[i + 1].quoted = True                 # -perm -u=s is a value
            if tok.text in ("-exec", "-execdir", "-ok", "-okdir"):
                return tokens[:i + 1], tokens[i + 1:]
    if tool == "ip" and [t.text for t in tokens[:2]] == ["netns", "exec"]:
        return tokens[:3], tokens[3:]
    return tokens, []


def tool_name(text):
    name = re.split(r"[\\/]", text.strip("\"'"))[-1]
    return name[:-4] if name.lower().endswith(".exe") else name


def parse(text, lang, first_line, where="block", depth=0):
    """Commands of a piece of code. first_line is the line number of its first row."""
    dialect = "bash" if lang in BASH else "powershell" if lang in POWERSHELL else "cmd"
    if dialect == "cmd":
        text = "\n".join("" if re.match(r"^\s*(rem\b|::)", row, re.I) else row for row in text.split("\n"))
    simple, nested = scan(text, dialect)
    found = []
    for offset, tokens, start, stop, joined in simple:
        tokens, inner = unwrap(tokens)
        if inner and depth < 3:
            found += parse(inner[1], inner[0], first_line + offset, where, depth + 1)
        if not tokens or tokens[0].text.lower() in SKIP:
            continue
        tool = tool_name(tokens[0].text)
        if not TOOL.match(tool):
            continue
        raw = " ".join(text[start:stop].split())
        own, other = split_inner(tool, tokens[1:]) if dialect == "bash" else (tokens[1:], [])
        found.append(Command(first_line + offset, lang, tool, own, raw, where, joined, "..." in raw or "…" in raw))
        if other and TOOL.match(tool_name(other[0].text)):
            found.append(Command(first_line + offset, lang, tool_name(other[0].text), other[1:], raw, where, joined, True))
    if depth < 3:
        for offset, inner in nested:
            found += parse(inner, lang, first_line + offset, where, depth + 1)
    return found


def dialect_of(rows, lang):
    """The language of a block, or powershell if it says bash and what it holds is PowerShell."""
    return "powershell" if lang in BASH and any(VERBS.search(r) for r in rows) else lang


def without_prompts(rows, lang):
    """If a block mixes commands and output, keep only what was typed. Returns (rows, had prompts)."""
    root = lang in ("shellsession", "console", "terminal")
    typed = [PROMPT.match(r) or (root and ROOT_PROMPT.match(r)) for r in rows]
    if not any(typed):
        return rows, False
    return [r[m.end():] if m else "" for r, m in zip(rows, typed)], True


def commands_in(doc, known=None):
    """All the commands of a document: code blocks, and inline code that starts with a known tool."""
    found = []
    for fence in doc.fences:
        if fence.lang not in CODE:
            continue
        rows = doc.lines[fence.start:(fence.end or len(doc.lines) + 1) - 1]
        rows, _ = without_prompts([r[fence.indent:] if r[:fence.indent].strip(" >") == "" else r for r in rows], fence.lang)
        found += parse("\n".join(rows), dialect_of(rows, fence.lang), fence.start + 1)
    if known:
        for n in range(1, len(doc.lines) + 1):
            if doc.kind[n] not in ("text", "table", "heading"):
                continue
            for _, span in doc.spans(n):
                span = span.replace("\\|", "|")
                if " " not in span:
                    continue
                head = tool_name(span.split()[0])
                lang = "powershell" if CMDLET.match(head) else "bash"
                for c in parse(span, lang, n, "inline"):
                    if known(c.tool) or (c.is_cmdlet and c.args):
                        found.append(c)
    for c in found:
        c.module = doc.module_at(c.line)
    return sorted(found, key=lambda c: c.line)
