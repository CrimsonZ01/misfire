#!/usr/bin/env python3
"""For maintainers: options read from the public source of the tools.

    python tools/options_from_source.py plugin/scripts/misfirelib/data/help-source.json          tools that a stock Kali does not carry
    python tools/options_from_source.py --newer plugin/scripts/misfirelib/data/help-newer.json   what NetExec and Impacket have added since

It needs the GitHub CLI, signed in. It downloads nothing to disk and runs none of the code: it
only reads the names of the options and functions. Each tool keeps the commit it was read from.
"""
import ast
import concurrent.futures
import datetime
import json
import re
import subprocess
import sys

SOURCES = [
    ("bloodyAD", "CravateRouge/bloodyAD", "", ["bloodyAD/main.py"] + [f"bloodyAD/cli_modules/{m}.py" for m in ("add", "get", "remove", "set", "msldap")], "bloody"),
    ("kerbrute", "ropnop/kerbrute", "", [f"cmd/{c}.go" for c in ("kerbrute", "bruteforce", "bruteuser", "passwordspray", "userenum", "version")], "cobra"),
    ("addspn", "dirkjanm/krbrelayx", "", ["addspn.py"], "argparse"),
    ("dnstool", "dirkjanm/krbrelayx", "", ["dnstool.py"], "argparse"),
    ("printerbug", "dirkjanm/krbrelayx", "", ["printerbug.py"], "argparse"),
    ("krbrelayx", "dirkjanm/krbrelayx", "", ["krbrelayx.py"], "argparse"),
    ("petitpotam", "topotam/PetitPotam", "", ["PetitPotam.py"], "argparse"),
    ("coercer", "p0dalirius/Coercer", "", ["coercer/__main__.py"], "argparse"),
    ("windapsearch.py", "ropnop/windapsearch", "", ["windapsearch.py"], "argparse"),
    ("windapsearch", "ropnop/go-windapsearch", "", ["pkg/windapsearch/windapsearch.go", "pkg/modules"], "pflag"),
    ("gettgtpkinit.py", "dirkjanm/PKINITtools", "", ["gettgtpkinit.py"], "argparse"),
    ("getnthash.py", "dirkjanm/PKINITtools", "", ["getnthash.py"], "argparse"),
    ("pxethiefy.py", "csandker/pxethiefy", "", ["pxethiefy.py"], "argparse"),
    ("privexchange.py", "dirkjanm/PrivExchange", "", ["privexchange.py"], "argparse"),
    ("gMSADumper.py", "micahvandeusen/gMSADumper", "", ["gMSADumper.py"], "argparse"),
    ("pywhisker.py", "ShutdownRepo/pywhisker", "", ["pywhisker/pywhisker.py"], "argparse"),
    ("targetedKerberoast.py", "ShutdownRepo/targetedKerberoast", "", ["targetedKerberoast.py"], "argparse"),
    ("ligolo-proxy", "nicocha30/ligolo-ng", "", ["cmd/proxy/main.go"], "goflag"),
    ("ligolo-agent", "nicocha30/ligolo-ng", "", ["cmd/agent/main.go"], "goflag"),
    ("Rubeus", "GhostPack/Rubeus", "", ["Rubeus/Domain/Info.cs", "Rubeus/Commands"], "usage"),
    ("PowerView", "PowerShellMafia/PowerSploit", "dev", ["Recon/PowerView.ps1"], "powershell"),
    ("Powermad", "Kevin-Robertson/Powermad", "", ["Powermad.ps1"], "powershell"),
]


def gh(path, raw=False):
    head = ["-H", "Accept: application/vnd.github.raw"] if raw else []
    done = subprocess.run(["gh", "api", path] + head, capture_output=True, timeout=60)
    if done.returncode:
        raise RuntimeError(f"{path}: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout.decode("utf-8-sig", "replace")


MANY = 99
NO_VALUE = {"store_true", "store_false", "store_const", "append_const", "count", "help", "version"}


def page(options=(), commands=(), args=None, flags=(), loose=()):
    """args: how many positional arguments it takes; flags: options without a value; loose: with a variable number of them."""
    out = {"options": sorted(set(options)), "subcommands": sorted(set(commands))}
    if args:
        out.update(args=list(args), flags=sorted(set(flags)), loose=sorted(set(loose)))
    return out


def positional(call):
    nargs = next((k.value.value for k in call.keywords if k.arg == "nargs" and isinstance(k.value, ast.Constant)), None)
    return {"?": (0, 1), "*": (0, MANY), "+": (1, MANY), None: (1, 1)}.get(nargs, (nargs, nargs) if isinstance(nargs, int) else (0, MANY))


def strings(call):
    return [a.value for a in call.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]


def from_argparse(texts):
    """Follow which parser each add_argument belongs to, including groups, subparsers and parents."""
    options, commands, owner, parents = {"": set()}, set(), {}, {}
    args, flags, loose, counted = {}, set(), set(), set()
    calls = [n for t in texts for n in ast.walk(ast.parse(t)) if isinstance(n, (ast.Assign, ast.Call))]
    name_of = lambda node: node.id if isinstance(node, ast.Name) else None
    for _ in range(2):                                      # second pass: names used before being seen
        for node in calls:
            call = node.value if isinstance(node, ast.Assign) else node
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
                if isinstance(node, ast.Assign) and isinstance(call, ast.Call) and getattr(call.func, "id", "") == "ArgumentParser":
                    owner.setdefault(name_of(node.targets[0]), "?" + str(name_of(node.targets[0])))
                continue
            method, base = call.func.attr, name_of(call.func.value)
            target = name_of(node.targets[0]) if isinstance(node, ast.Assign) else None
            if method == "ArgumentParser" and target:
                owner.setdefault(target, "?" + target)
            elif method == "add_parser" and strings(call):
                commands.add(strings(call)[0])
                if target:
                    owner[target] = strings(call)[0]
                for k in call.keywords:
                    if k.arg == "parents" and isinstance(k.value, ast.List):
                        parents[strings(call)[0]] = [name_of(e) for e in k.value.elts]
            elif method in ("add_argument_group", "add_mutually_exclusive_group") and target:
                owner[target] = owner.get(base, "?" + str(base))
            elif method == "add_argument":
                where, names = owner.get(base, "?" + str(base)), [s for s in strings(call) if s.startswith("-")]
                options.setdefault(where, set()).update(names)
                action = next((k.value.value for k in call.keywords if k.arg == "action" and isinstance(k.value, ast.Constant)), "")
                if names and action in NO_VALUE:
                    flags.update(names)
                elif names and any(k.arg == "nargs" for k in call.keywords):
                    loose.update(names)
                elif not names and id(call) not in counted:
                    counted.add(id(call))
                    low, high = args.get(base, (0, 0))
                    more = positional(call)
                    args[base] = (low + more[0], high + more[1])
    known = {o for names in parents.values() for o in (owner.get(p, "") for p in names)}
    for where in [w for w in options if w.startswith("?") and w not in known]:
        options[""] |= options[where]
    flags |= {"-h", "--help"}
    total = (sum(a for a, _ in args.values()), sum(b for _, b in args.values()))
    pages = {"": page(options[""] | {"-h", "--help"}, commands, None if commands else total, flags, loose)}
    for c in commands:
        mine = set(options.get(c, ())) | {"-h", "--help"}
        for p in parents.get(c, []):
            mine |= options.get(owner.get(p, ""), set())
        pages[c] = page(mine)
    pages[""]["_flags"], pages[""]["_loose"] = flags, loose
    return pages


def from_bloody(texts):
    """bloodyAD builds its command line from the functions of each module."""
    top = from_argparse(texts[:1])[""]
    pages = {"": page(top["options"], ["add", "get", "remove", "set", "msldap"])}
    for group, text in zip(("add", "get", "remove", "set", "msldap"), texts[1:]):
        names = []
        for f in ast.parse(text).body:
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and not f.name.startswith("_"):
                names.append(f.name)
                needed = len(f.args.args) - len(f.args.defaults) - 1      # the first one is the connection
                named = [(("-" if len(a.arg) == 1 else "--") + a.arg.replace("_", "-"), d) for a, d in zip(f.args.args[needed + 1:], f.args.defaults)]
                switches = [n for n, d in named if isinstance(d, ast.Constant) and isinstance(d.value, bool)]
                pages[f"{group} {f.name}"] = page(["-h", "--help"] + [n for n, _ in named], (), (needed, needed), top["_flags"] | set(switches), top["_loose"])
        pages[group] = page(["-h", "--help"], names)
    return pages


def from_cobra(texts):
    flag = re.compile(r'(Persistent)?Flags\(\)\.\w+\(\s*(?:&[\w.]+,\s*)?"([\w-]+)"(?:,\s*"(\w)")?')
    pages, everywhere, args = {}, {"-h", "--help"}, {}
    for text in texts:
        use = re.search(r'Use:\s*"([\w-]+)', text)
        mine = {o for _, name, short in flag.findall(text) for o in ["--" + name] + (["-" + short] if short else [])}
        if "rootCmd" in text and "PersistentFlags" in text:
            everywhere |= mine
        elif use:
            pages[use.group(1)] = mine
            exact = re.search(r"Args:\s*cobra\.ExactArgs\((\d)\)", text)
            args[use.group(1)] = (int(exact.group(1)),) * 2 if exact else None
    switches = {o for text in texts for name, short in re.findall(r'Flags\(\)\.BoolVarP?\(\s*&[\w.]+,\s*"([\w-]+)"(?:,\s*"(\w)")?', text)
                for o in ["--" + name] + (["-" + short] if short else [])} | {"-h", "--help"}
    return dict({"": page(everywhere, list(pages) + ["help"])}, **{c: page(m | {"-h", "--help"}, (), args[c], switches) for c, m in pages.items()})


def from_goflag(texts):
    names = re.findall(r'flag\.\w+\(\s*(?:&[\w.]+,\s*)?"([\w-]+)"', "\n".join(texts))
    return {"": page([d + n for n in names for d in ("-", "--")] + ["-h", "--help"])}


def from_pflag(texts):
    found = re.findall(r'\.\w+VarP?\(\s*&?[\w.\[\]]+,\s*"([\w-]+)"(?:,\s*"(\w)")?', "\n".join(texts))
    return {"": page(["--" + n for n, _ in found] + ["-" + s for _, s in found if s] + ["-h", "--help"])}


def from_usage(texts):
    """Rubeus: what its help says for each command, plus every argument its code looks up."""
    found = {}
    for text in texts[1:]:
        verb = re.search(r'CommandName\s*(?:=>|=)\s*"(\w+)"', text)
        if verb:
            found.setdefault(verb.group(1), set()).update(re.findall(r'"(/[a-zA-Z]\w*)"', text))
    for verb, rest in re.findall(r"^\s*\w+\.exe (\w+)([^\r\n]*)", "\n".join(texts), re.M):
        found.setdefault(verb, set()).update("/" + o for o in re.findall(r"(?<![\w:\\.-])/([a-zA-Z]\w*)", rest))
    everywhere = {"/nowrap", "/consoleoutfile", "/debug", "/quiet"}
    return dict({"": page(everywhere, found)}, **{v: page(o | everywhere) for v, o in found.items()})


def from_powershell(text):
    """Functions of a script and the parameters each one declares."""
    found = {}
    parts = re.split(r"^\s*(?:function|filter)\s+(?:script:)?([A-Za-z]+-[A-Za-z0-9]+)\s*\{?", text, flags=re.M | re.I)
    for name, body in zip(parts[1::2], parts[2::2]):
        body = re.sub(r"<#.*?#>", "", body, flags=re.S)
        start = re.search(r"\bparam\s*\(", body, re.I)
        if not start:
            found[name] = []
            continue
        depth, i = 1, start.end()
        while i < len(body) and depth:
            depth += {"(": 1, ")": -1}.get(body[i], 0)
            i += 1
        block = body[start.end():i]
        names = {"-" + a for group in re.findall(r"\[Alias\(([^)]*)\)\]", block, re.I) for a in re.findall(r"['\"]([\w-]+)['\"]", group)}
        block = re.sub(r"\[(?:Validate\w+|Alias|Parameter)\((?:[^()]|\([^()]*\))*\)\]", "", block, flags=re.I)
        names |= {"-" + p for p in re.findall(r"(?:^|\]|,)\s*\$(\w+)", block, re.M)}
        names |= {"-" + p for p in re.findall(r"New-DynamicParameter\s+-Name\s+'?(\w+)", body)}
        found[name] = sorted(names)
    for alias, target in re.findall(r"^\s*(?:Set|New)-Alias\s+([\w-]+)\s+([\w-]+)", text, re.M | re.I):
        if target in found and re.match(r"^\w+-(?!AD)\w+$", alias):    # Get-ADObject is also Microsoft's own
            found[alias] = found[target]
    return found


def one(source):
    tool, repo, branch, files, how = source
    ref = f"?ref={branch}" if branch else ""
    texts = []
    for f in files:
        if "." in f.rsplit("/", 1)[-1]:
            texts.append(gh(f"repos/{repo}/contents/{f}{ref}", raw=True))
        else:                                               # a whole folder
            inside = [x["path"] for x in json.loads(gh(f"repos/{repo}/contents/{f}{ref}")) if x["type"] == "file"]
            with concurrent.futures.ThreadPoolExecutor(8) as pool:
                texts += pool.map(lambda x: gh(f"repos/{repo}/contents/{x}{ref}", raw=True), inside)
    commit = json.loads(gh(f"repos/{repo}/commits?per_page=1" + (f"&sha={branch}" if branch else "")))[0]
    stamp = f"{commit['commit']['committer']['date'][:10]} ({commit['sha'][:7]})"
    if how == "powershell":
        return tool, repo, stamp, None, from_powershell("\n".join(texts))
    clean = lambda pages: {name: {k: v for k, v in p.items() if k[0] != "_"} for name, p in pages.items()}
    parse = {"argparse": from_argparse, "bloody": from_bloody, "cobra": from_cobra, "goflag": from_goflag, "pflag": from_pflag, "usage": from_usage}[how]
    return tool, repo, stamp, clean(parse(texts)), None


def newest():
    """Options and modules of the latest NetExec and Impacket, which move faster than any distribution."""
    def commit(repo):
        c = json.loads(gh(f"repos/{repo}/commits?per_page=1"))[0]
        return f"github.com/{repo}, {c['commit']['committer']['date'][:10]} ({c['sha'][:7]})"

    def listing(repo, folder):
        return [x["path"] for x in json.loads(gh(f"repos/{repo}/contents/{folder}")) if x["path"].endswith(".py") or x["type"] == "dir"]
    nxc, impacket = "Pennyw0rth/NetExec", "fortra/impacket"
    protocols = [p.rsplit("/", 1)[-1] for p in listing(nxc, "nxc/protocols") if not p.endswith(".py")]
    names = {("nxc", ""): "nxc/cli.py", **{("nxc", p): f"nxc/protocols/{p}/proto_args.py" for p in protocols}}
    modules = [p for p in listing(nxc, "nxc/modules") if p.endswith(".py")]
    scripts = [p for p in listing(impacket, "examples") if p.endswith(".py")]
    with concurrent.futures.ThreadPoolExecutor(10) as pool:
        read = lambda job: gh(f"repos/{job[0]}/contents/{job[1]}", raw=True)
        texts = dict(zip(names, pool.map(read, [(nxc, f) for f in names.values()])))
        code = list(pool.map(read, [(nxc, m) for m in modules]))
        examples = dict(zip(scripts, pool.map(read, [(impacket, s) for s in scripts])))
    tools, found = {"nxc": {}}, {}
    for (_, path), text in texts.items():
        pages = from_argparse([text])
        tools["nxc"][path] = sorted({o for p in pages.values() for o in p["options"]})
    for text in code:
        name = re.search(r'^\s+name\s*(?::\s*\w+\s*)?=\s*["\']([\w-]+)["\']', text, re.M)
        where = re.search(r"^\s+supported_protocols\s*(?::[^=]+)?=\s*\[([^\]]*)\]", text, re.M)
        if name and where:
            wants = sorted(set(re.findall(r'["\']([A-Z][A-Z0-9_]*)["\'] (?:not )?in module_options|module_options(?:\.get\(|\[)["\']([A-Z][A-Z0-9_]*)["\']', text)))
            for p in re.findall(r"[\w-]+", where.group(1)):
                found.setdefault(p, {})[name.group(1)] = sorted({a or b for a, b in wants})
    for script, text in examples.items():
        tools["impacket-" + script.rsplit("/", 1)[-1][:-3]] = {"": sorted({o for p in from_argparse([text]).values() for o in p["options"]})}
    return {"format": 1, "collected": datetime.date.today().isoformat(), "origin": {"nxc": commit(nxc), "impacket": commit(impacket)}, "newer": tools, "newer_modules": found}


def main():
    if sys.argv[1] == "--newer":
        result = newest()
        with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(result, sort_keys=True, separators=(",", ":")).replace('},"', '},\n"') + "\n")
        return print(result["origin"], len(result["newer"]), "tools,", {p: len(m) for p, m in result["newer_modules"].items()}, file=sys.stderr)
    tools, cmdlets, origin = {}, {}, {}
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for tool, repo, stamp, pages, functions in pool.map(one, SOURCES):
            origin[tool] = f"github.com/{repo}, {stamp}"
            if functions is not None:
                cmdlets.update(functions)
                print(f"  {tool}: {len(functions)} functions, {stamp}", file=sys.stderr)
            else:
                tools[tool] = {"version": stamp, "help": pages}
                print(f"  {tool}: {sum(len(p['options']) for p in pages.values())} options, {sorted(pages[''] ['subcommands'])}, {stamp}", file=sys.stderr)
    result = {"format": 1, "collected": datetime.date.today().isoformat(), "system": "public source code", "origin": origin, "tools": tools, "cmdlets": cmdlets}
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=1, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
