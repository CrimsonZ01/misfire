#!/usr/bin/env python3
"""Collect the real options of your command-line tools, so Misfire can check notes against them.

Copy this one file to the machine that has the tools (your Kali, for example) and run:

    python3 collect_help.py -o help.json                   the usual tools
    python3 collect_help.py --tools tools.txt -o help.json  the ones your notes use

It only ever runs `<tool> [subcommand] --help` and similar, and reads a few manual pages. It never runs a command taken from
your notes, never goes through a shell and needs no network. Python 3.8 or later, no dependencies.
"""
import argparse
import concurrent.futures
import datetime
import json
import os
import platform
import re
import shutil
import subprocess
import sys

DEFAULT_TOOLS = """
nxc crackmapexec bloodyAD bloodhound-python bloodhound-ce-python certipy-ad coercer
kerbrute evil-winrm responder mitm6 ldapdomaindump windapsearch smbclient smbmap rpcclient ldapsearch
enum4linux enum4linux-ng nbtscan snmpwalk onesixtyone nmap masscan fping ffuf gobuster feroxbuster wfuzz
dirsearch nikto whatweb wpscan sqlmap hydra medusa hashcat john msfvenom chisel ligolo-proxy
proxychains4 socat xfreerdp xfreerdp3 rdesktop addspn dnstool printerbug krbrelayx petitpotam
pypykatz lsassy sliver-client aircrack-ng airodump-ng aireplay-ng airmon-ng wifite tcpdump tshark
curl wget nc ncat ssh scp dig searchsploit exiftool binwalk
""".split()

# Tools that only show part of their options unless asked in another way. All these screens are added up.
SPECIAL = {
    "curl": [["--help", "all"]],
    "sqlmap": [["-hh"]],
    "wpscan": [["--hh"]],
    "nikto": [["-H"], ["-Help"]],
    "masscan": [["--nmap"], ["--help"], []],
    "john": [["--help"], ["--list=hidden-options"]],
    "msfvenom": [["--help"]],
    "hashcat": [["--help"]],
    "airodump-ng": [["--help"]],
    "wifite": [["-h", "-v"]],
    "hping3": [["--help"], ["--icmp-help"]],
}
# Their --help sends you to the manual for the rest of the options, or only prints one line of letters.
MANUAL = {"nmap", "masscan", "tcpdump", "ssh", "scp", "snmpwalk", "tshark", "aircrack-ng", "aireplay-ng", "airodump-ng"}
NAME = re.compile(r"^[A-Za-z][\w.+-]{0,40}$")
OPTION = re.compile(r"(?:^|(?<=[\s\[(,|/'\"`]))(--?[A-Za-z0-9?][\w?-]*(?:\.\d+)?)")
JOINED = re.compile(r"(?:^|(?<=[\s\[(,|]))(--?)([A-Za-z]{1,3}(?:/[A-Za-z]{1,3})+)(?![\w-])")
EITHER = re.compile(r"(--?)\[(no-?)\]([a-z][\w-]*)")
SHORTER = re.compile(r"(?<![\w-])(--?[A-Za-z]+)\[([a-z]+)\]")
CLUSTER = re.compile(r"\[-([A-Za-z0-9]{4,})\]")
SLASH_LINE = re.compile(r"^\s*([/+-][A-Za-z][\w-]*)", re.M)
BRACES = re.compile(r"\{([A-Za-z][\w.-]*(?:,\s*[\w.-]+)+)\}")
CHOICES = re.compile(r"(?:^|[\s\[(|])-{1,2}[A-Za-z][\w-]*[ =]*\[?$")   # -exec-method [{smbexec,wmiexec}] are values
SECTION = re.compile(r"^\s*(?:available\s+|sub)?commands?\s*:?\s*$", re.I)
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def parse_help(text):
    """Turn a help screen into the options and subcommands it announces."""
    text = ANSI.sub("", text).replace("\t", "    ")
    options = {o.rstrip("-") for o in OPTION.findall(text)}
    for dash, group in JOINED.findall(text):                # nmap and wfuzz style: -sS/sT/sA, --hc/hl/hw
        options.update(dash + part for part in group.split("/"))
    for start, rest in SHORTER.findall(text):               # iproute style: -br[ief]
        options.update((start, start + rest))
    for dash, no, name in EITHER.findall(text):             # --[no-]update, and sqlite3's -[no]header
        options.update((dash + name, dash + no + name))
    for cluster in CLUSTER.findall(text):                   # ssh style: [-46AaCfGg]
        if re.search(r"[A-Z0-9]", cluster) and re.search(r"[a-z]", cluster):
            options.discard("-" + cluster)
            options.update("-" + letter for letter in cluster)
    slash = [o for o in SLASH_LINE.findall(text) if o[0] == "/"]
    if len(slash) >= 5:                                     # xfreerdp style: /v:<server> +clipboard
        options.update(o for o in SLASH_LINE.findall(text) if o[0] in "/+")
    commands = set()
    for m in BRACES.finditer(text):                         # argparse: {smb,ldap,...}
        if not CHOICES.search(text[max(0, m.start() - 60):m.start()]):
            commands.update(c.strip() for c in m.group(1).split(","))
    lines = text.split("\n")
    for i, line in enumerate(lines):                        # cobra, click: "Available Commands:"
        if not SECTION.match(line):
            continue
        for row in lines[i + 1:]:
            if row.strip() and not row.startswith(" "):
                break
            m = re.match(r"^\s{1,8}([a-z][\w-]*)(?:,\s*[\w-]+)*(?:\s{2,}|\s*$)", row)
            if m:
                commands.add(m.group(1))
    return {
        "options": sorted(o for o in options if len(o) > 1 and o not in ("--",)),
        "subcommands": sorted(c for c in commands if NAME.match(c)),
    }


def run(argv, timeout=25):
    env = dict(os.environ, COLUMNS="200", TERM="dumb", NO_COLOR="1", PAGER="cat", PYTHONWARNINGS="ignore")
    try:
        done = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout, env=env)
        return done.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return ""


def help_text(argv):
    """The help screen of a tool, whichever way it likes to be asked."""
    if len(argv) == 1 and argv[0] in SPECIAL:
        return "\n".join(run(argv + ask) for ask in SPECIAL[argv[0]])
    best = ""
    for ask in [["--help"], ["-h"], ["-help"], ["help"]]:
        text = run(argv + ask)
        if len(parse_help(text)["options"]) > len(parse_help(best)["options"]):
            best = text
        if len(parse_help(best)["options"]) >= 4:
            break
    return best


def version_of(tool):
    """Version of the package that installed the tool (Debian, Kali, Ubuntu)."""
    path = shutil.which(tool)
    if not path or not shutil.which("dpkg-query"):
        return ""
    if tool.startswith("impacket-"):                        # small wrappers around the real package
        version = run(["dpkg-query", "-W", "-f", "${Version}", "python3-impacket"]).strip()
        return "" if "no packages" in version else version
    for candidate in (path, os.path.realpath(path)):
        owner = run(["dpkg-query", "-S", candidate]).split(":")[0].strip()
        if owner and " " not in owner and owner != "dpkg-query":
            return run(["dpkg-query", "-W", "-f", "${Version}", owner]).strip()
    return ""


def modules_of(tool, protocols, with_options):
    """NetExec keeps part of its options in modules, and each protocol has its own."""
    found, jobs = {}, {}
    run([tool, protocols[0], "-L"], 90)                     # the very first run creates its workspace
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for proto, text in zip(protocols, pool.map(lambda p: run([tool, p, "-L"], 90), protocols)):
            rows = re.findall(r"^\s*\[\*\]\s+([\w-]+)\s+(.*)$", ANSI.sub("", text), re.M)
            if rows:                                        # a removed module is still listed, but only prints a notice
                found[proto] = {n: ["[REMOVED]"] if "[REMOVED]" in about else [] for n, about in sorted(rows)}
        if with_options:
            for proto, names in found.items():
                for name in (n for n, state in names.items() if not state):
                    jobs[pool.submit(run, [tool, proto, "-M", name, "--options"], 60)] = (proto, name)
            for job in concurrent.futures.as_completed(jobs):
                proto, name = jobs[job]
                found[proto][name] = sorted(set(re.findall(r"^\s*([A-Z][A-Z0-9_]{1,30}(?=\s|:|$)|[A-Z](?=\s{2,}|:))", ANSI.sub("", job.result()), re.M)))
    return found


def collect(tool, depth, module_options):
    if not shutil.which(tool):
        return None
    top = parse_help(help_text([tool]))
    if tool in MANUAL:                                      # only its options: the prose is full of other things
        top["options"] = sorted(set(top["options"]) | set(parse_help(run(["man", "-P", "cat", tool]))["options"]))
    pages = {"": top}
    level = [[c] for c in top["subcommands"][:60]]
    for _ in range(depth):
        following = []
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for path, text in zip(level, pool.map(lambda p: help_text([tool] + p), level)):
                page, parent = parse_help(text), pages[" ".join(path[:-1])]
                if not page["options"]:
                    continue
                if page["options"] == parent["options"]:    # an argument with fixed values, not a real subcommand
                    parent.setdefault("same", []).append(path[-1])
                    continue
                pages[" ".join(path)] = page
                following += [path + [c] for c in page["subcommands"][:60] if c not in path]
        level = following
    entry = {"version": version_of(tool), "help": pages}
    if tool in ("nxc", "netexec", "crackmapexec"):
        entry["modules"] = modules_of(tool, [p for p in top["subcommands"]], module_options)
    return entry if any(p["options"] for p in pages.values()) else None


def main():
    parser = argparse.ArgumentParser(description="Collect the options of your tools for Misfire. It only runs --help.")
    parser.add_argument("-o", "--output", default="help.json", help="file to write (default: help.json)")
    parser.add_argument("--tools", help="text file with one tool per line (default: a list of common ones)")
    parser.add_argument("--depth", type=int, default=2, help="levels of subcommands to follow (default: 2)")
    parser.add_argument("--module-options", action="store_true", help="also ask NetExec for the options of every module (slow)")
    args = parser.parse_args()
    wanted = DEFAULT_TOOLS
    if args.tools:
        with open(args.tools, encoding="utf-8") as f:
            wanted = [w.strip() for w in f if w.strip() and not w.startswith("#")]
    wanted = [w for w in dict.fromkeys(wanted) if NAME.match(w)]
    impacket = sorted({f for d in os.get_exec_path() if os.path.isdir(d) for f in os.listdir(d) if f.startswith("impacket-")})
    if not args.tools or any(w.startswith("impacket-") for w in wanted):
        wanted += [t for t in impacket if t not in wanted]
    system = platform.platform()
    if os.path.exists("/etc/os-release"):
        with open("/etc/os-release", encoding="utf-8") as f:
            release = dict(line.rstrip().split("=", 1) for line in f if "=" in line)
        system = (release.get("NAME", "") + " " + release.get("VERSION_ID", "")).replace('"', "").strip()
    tools, missing = {}, []
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for tool, entry in zip(wanted, pool.map(lambda t: collect(t, args.depth, args.module_options), wanted)):
            if entry:
                tools[tool] = entry
                print(f"  {tool} {entry['version']}: {sum(len(p['options']) for p in entry['help'].values())} options", file=sys.stderr)
            else:
                missing.append(tool)
    result = {"format": 1, "collected": datetime.date.today().isoformat(), "system": system, "tools": tools}
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1, sort_keys=True)
    print(f"{len(tools)} tools written to {args.output}. Not installed here: {' '.join(missing) or 'none'}", file=sys.stderr)


if __name__ == "__main__":
    main()
