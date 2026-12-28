"""Compare the commands in the notes with the options their tools really have.

The options come from help screens collected with collect_help.py. Misfire ships one collection
made on Kali; a newer one of your own, saved in .misfire/help/, wins over it.
"""
import difflib
import glob
import json
import os
import re

from .shell import BASH, POWERSHELL, option_name

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PLAIN = re.compile(r"^[a-z][a-z0-9_-]{1,30}$")
COMMON = {"-" + p for p in """verbose debug erroraction warningaction informationaction progressaction errorvariable
warningvariable informationvariable outvariable outbuffer pipelinevariable whatif confirm ea wa ev ov""".split()}


def read_json(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def at_least(version, since):
    """True for the same version or a later one, and when the version is not known."""
    have = [int(n) for n in re.findall(r"\d+", (version or "").split("-")[0])]
    return not have or have >= [int(n) for n in since.split(".")]


class Problem:
    """Something in a command that its tool does not have."""
    def __init__(self, kind, what, near=()):
        self.kind, self.what, self.near = kind, what, list(near)


class Result:
    def __init__(self, status, problems=(), tool="", version=""):
        self.status, self.problems, self.tool, self.version = status, list(problems), tool, version


class HelpDB:
    def __init__(self, folder=None):
        names = read_json("tools.json")
        self.aliases = {k.lower(): v for k, v in names["aliases"].items()}
        self.system = {w.lower() for w in names["system"]}
        self.any_dash = set(names["one_or_two_dashes"])
        self.unlisted = names["unlisted"]                   # they work and their help does not say so: read in the source
        self.minus_no = set(names["accept_no"])             # --no-X turns off any --X
        self.retired = names["retired"]                     # still accepted and they do nothing: only the source says so
        self.tools, self.cmdlets, self.origin = {}, {}, {}
        self.newer, self.newer_modules = {}, {}             # what NetExec and Impacket have added since that Kali
        files = sorted(glob.glob(os.path.join(DATA, "help-*.json")))
        if folder and os.path.isdir(folder):
            files += sorted(glob.glob(os.path.join(folder, "*.json")), key=os.path.getmtime)
        for path in files:
            with open(path, encoding="utf-8") as f:
                part = json.load(f)
            stamp = f"{part.get('system', '?')}, {part.get('collected', '?')}"
            self.newer.update(part.get("newer", {}))
            self.newer_modules.update(part.get("newer_modules", {}))
            for name, entry in part.get("tools", {}).items():
                name = self.canonical(name)
                self.tools[name], self.origin[name] = entry, stamp
                if not path.startswith(DATA):               # collected by the person: theirs is the version that counts
                    self.newer.pop(name, None)
                    self.newer_modules = {} if name == "nxc" else self.newer_modules
            for name, params in part.get("cmdlets", {}).items():
                self.cmdlets[name.lower()] = (name, params)
        for name, pages in self.newer.items():
            self.tools.setdefault(name, {"version": "", "help": {"": {"options": pages[""], "subcommands": []}}})
            self.origin.setdefault(name, "latest source code")
        self.by_lower = {t.lower(): t for t in self.tools}

    def canonical(self, tool):
        return self.aliases.get(tool.lower(), tool)

    def knows(self, tool):
        tool = self.canonical(tool)
        return tool.lower() in self.by_lower or tool.lower() in self.cmdlets or tool.startswith("impacket-")

    def named(self, tool):
        """A name that can only be a tool, for code in the middle of a sentence. `find -vulnerable` may well be Certipy's."""
        key = self.by_lower.get(self.canonical(tool).lower())
        return self.knows(tool) and not (key and self.tools[key].get("only"))

    def is_system(self, tool):
        return tool.lower() in self.system

    def check(self, cmd):
        """Result of comparing a command with its tool. Kept on the command, because it is asked often."""
        if cmd.result is None:
            cmd.result = self._check(cmd)
        return cmd.result

    def _check(self, cmd):
        name = self.canonical(cmd.tool)
        if name.lower() in ("curl", "wget") and cmd.lang in POWERSHELL and any(o.lower() in ("-uri", "-outfile", "-usebasicparsing") for o, _ in cmd.options()):
            name = "Invoke-WebRequest"                      # their alias in Windows PowerShell
        if cmd.is_cmdlet or name.lower() in self.cmdlets:
            return self._cmdlet(cmd, name)
        if re.match(r"^impacket-\w+\.py$", name):
            return Result("problem", [Problem("name", name, [name[:-3]])], name)
        key = self.by_lower.get(name.lower())
        if key:
            return self._tool(cmd, key)
        if name.startswith("impacket-") and sum(t.startswith("impacket-") for t in self.tools) > 30:
            near = difflib.get_close_matches(name, [t for t in self.tools if t.startswith("impacket-")], 2, 0.75)
            return Result("problem", [Problem("name", name, near)], name)
        return Result("system" if self.is_system(name) else "unknown", tool=name)

    def _cmdlet(self, cmd, name):
        found = self.cmdlets.get(name.lower())
        if not found:
            return Result("system" if self.is_system(name) else "unknown", tool=cmd.tool)
        proper, params = found
        valid = {p.lower() for p in params} | COMMON
        problems = []
        for option, _ in cmd.options():
            low = option.lower()
            if not any(p == low or p.startswith(low) for p in valid):
                problems.append(Problem("option", option, difflib.get_close_matches(option, params, 2, 0.6)))
        return Result("problem" if problems else "ok", problems, proper, "Windows PowerShell 5.1")

    def _tool(self, cmd, key):
        entry = self.tools[key]
        if entry.get("only") == "linux" and cmd.lang not in BASH:    # whoami, net or tree are other programs on Windows
            return Result("system", tool=key)
        pages, path, problems = entry["help"], [], []
        newer = self.newer.get(key, {})
        valid, complete = set(pages[""]["options"]) | set(self.unlisted.get(key, ())) | set(newer.get("", ())), True
        looking = True
        for word, doubtful in cmd.words():
            page = pages.get(" ".join(path))
            subs = page["subcommands"] + ([] if path else [p for p in newer if p]) if page else []
            if not subs or not looking:
                break
            if word in subs:
                if word in page.get("same", ()):            # shares the options of its parent
                    looking = False
                    continue
                path.append(word)
                page = pages.get(" ".join(path))
                valid |= set(newer.get(" ".join(path), ()))
                if page:
                    valid |= set(page["options"])
                else:
                    complete = False                        # its help was not collected
            elif re.match(r"^v?\d+\.\d", word):              # "Certipy v4.0.0 - by ...": its banner, not a command
                return Result("unknown", tool=key)
            elif not doubtful and PLAIN.match(word) and not cmd.partial:
                problems.append(Problem("subcommand", " ".join([key] + path + [word]), difflib.get_close_matches(word, subs, 3, 0.5) or subs[:6]))
                looking = False
        if pages[""]["subcommands"] and not path and not problems:
            return Result("unknown", tool=key, version=entry.get("version", ""))    # "nxc <PROTO> ..." could be any of them
        slash = {o.lstrip("/+-") for o in valid} if sum(o[0] == "/" for o in valid) > 5 else set()
        retired = {o: use for o, (since, use) in self.retired.get(" ".join([key] + path), {}).items() if at_least(entry.get("version"), since)}
        options = cmd.options()
        if not problems:
            for option, value in options:
                if option in retired:
                    problems.append(Problem("retired", option, [retired[option]]))
                    continue
                if option in ("-h", "--help") or self._has(option, valid, slash) or (option[0] in "+/" and not slash):    # without them, /x is a path
                    continue
                if key in self.minus_no and option.startswith("--no-") and "--" + option[5:] in valid:
                    continue
                if key in self.any_dash and self._has("-" + option if option[1] != "-" else option[1:], valid, slash):
                    continue
                if complete and len(valid) >= 3:
                    pool = [o for o in valid if len(o) > 2 and o not in retired]
                    problems.append(Problem("option", option, difflib.get_close_matches(option, pool, 2, 0.6)))
            problems += self._modules(entry, path, cmd)
            problems += [] if problems else self._arguments(pages.get(" ".join(path)), path, cmd)
        status = "problem" if problems else "ok" if complete and (options or path) else "ok" if complete else "unknown"
        return Result(status, problems, " ".join([key] + path), entry.get("version", ""))

    @staticmethod
    def _has(option, valid, slash):
        if option in valid:
            return True
        if slash:                                           # /x, +x and -x are the same switch in xfreerdp
            return option[1:] in slash
        if option.startswith("--"):
            return any(o.startswith(option) for o in valid)  # argparse accepts unambiguous beginnings
        letters = option[1:]
        if len(letters) > 1:
            if re.fullmatch("(?:" + "|".join(sorted((re.escape(o[1:]) for o in valid if re.match(r"-\w{1,2}$", o)), key=len, reverse=True) or ["(?!)"]) + ")+", letters):
                return True                                  # -la, and wget's -mnp
            if re.match(r"^[A-Za-z]\d", letters) and option[:2] in valid:   # -T4, -p80
                return True
            if all(option[:2] + c in valid for c in letters[1:]):           # nmap -sCV
                return True
            words = sum(o[0] == "-" and o[1] != "-" and len(o) > 2 for o in valid)
            if words < 3 and option[:2] in valid and not any(o.startswith("-" + option) for o in valid):
                return True                                  # ssh -oPort=22: the value goes stuck to its letter
        return False

    @staticmethod
    def _arguments(page, path, cmd):
        """Too many or too few plain arguments, where the source of the tool says how many it takes."""
        if not page or "args" not in page or cmd.partial or cmd.where != "block" or not cmd.args:
            return []
        if any(re.search(r"[\[\]]", t.text) for t in cmd.args if not t.quoted):    # "[DC IP]", or a usage line
            return []
        count, skip, seen = 0, False, list(path)
        for tok in cmd.args:
            name = option_name(tok)
            if name:
                if name in page["loose"]:
                    return []
                skip = name not in page["flags"] and not re.search(r"[=]", tok.text)
            elif skip:
                skip = False
            elif seen and tok.text == seen[0]:
                seen.pop(0)
            else:
                count += 1
        low, high = page["args"]
        if low <= count <= high:
            return []
        return [Problem("arguments", (count, low, high))]

    def _modules(self, entry, path, cmd):
        """nxc smb ... -M spider_plus -o KEY=VALUE: the module must exist in that protocol."""
        modules = entry.get("modules", {}).get(path[0]) if path else None
        if not modules:
            return []
        modules = dict(modules)
        for name, wants in self.newer_modules.get(path[0], {}).items():
            if modules.get(name) != ["[REMOVED]"]:
                modules[name] = sorted({*modules[name], *wants}) if modules.get(name) else wants
        problems = []
        current = None
        options = cmd.args
        for i, tok in enumerate(options):
            following = options[i + 1].text if i + 1 < len(options) else ""
            if tok.text in ("-M", "--module") and re.match(r"^[\w-]+$", following):
                if following in modules and modules[following] != ["[REMOVED]"]:
                    current = following
                    continue
                if following in modules:
                    problems.append(Problem("module-removed", following, ["coerce_plus"] if "coerce_plus" in modules else []))
                    current = None
                    continue
                near = [m for m in modules if m.lower() == following.lower()]
                near = near or [f"{m} ({p})" for p, ms in entry["modules"].items() for m in ms if m.lower() == following.lower()]
                near = near or difflib.get_close_matches(following, modules, 2, 0.6)
                problems.append(Problem("module", following, near))
                current = None
            elif tok.text == "-o" and current and modules[current]:
                for word in options[i + 1:]:
                    m = re.match(r"^([A-Za-z][A-Za-z0-9_]*)=", word.text)
                    if not m:
                        break
                    if m.group(1).upper() not in modules[current]:
                        problems.append(Problem("module-option", f"{current}: {m.group(1)}", difflib.get_close_matches(m.group(1).upper(), modules[current], 2, 0.5) or modules[current][:5]))
        return problems


def signature(cmd, db):
    """What identifies a command whatever its values are: tool, subcommands and option names."""
    result = db.check(cmd)
    names = sorted({o.lower() if cmd.is_cmdlet else o for o, _ in cmd.options()})
    return " ".join([result.tool or cmd.tool] + names)
