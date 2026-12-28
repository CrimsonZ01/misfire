"""Comparing commands with the options their tools really have."""
import json
import pathlib
import tempfile
import unittest

from support import ROOT
import collect_help
from misfirelib import shell
from misfirelib.document import Document
from misfirelib.helpdb import HelpDB, at_least

DB = HelpDB()


def check(text, lang="bash"):
    result = DB.check(shell.parse(text, lang, 1)[0])
    return result.status, [(p.kind, p.what) for p in result.problems]


class RealTools(unittest.TestCase):
    def good(self, *texts, lang="bash"):
        for text in texts:
            self.assertEqual(check(text, lang), ("ok", []), text)

    def test_correct_commands_pass(self):
        self.good("nxc smb <RHOST> -u <USER> -p '<PASS>' --shares", "nmap -sCV -p- -T4 -Pn <RHOST>", "hashcat -m 13100 <HASH_FILE> rockyou.txt",
                  "bloodhound-python -c All -u <USER> -p '<PASS>' -d <DOMAIN> -ns <DC_IP> --zip", "smbclient -L //<RHOST> -U '<USER>%<PASS>'",
                  "impacket-secretsdump '<DOMAIN>/<USER>:<PASS>@<DC_IP>' -just-dc-user <TARGET_USER>", "curl --tlsv1.2 -sSf <URL>", "dig +short <DOMAIN>",
                  "xfreerdp /v:<RHOST> /u:<USER> /p:'<PASS>' /cert:ignore +clipboard /dynamic-resolution",
                  "certipy-ad find -u '<USER>@<DOMAIN>' -p '<PASS>' -dc-ip <DC_IP> -vulnerable -stdout",
                  "bloodyAD --host <DC_IP> -d <DOMAIN> -u <USER> -p '<PASS>' set object <TARGET_USER> servicePrincipalName -v '<SPN>'",
                  "nxc smb <RHOST> -u <USER> -p '<PASS>' -M spider_plus -o DOWNLOAD_FLAG=True")
        self.good("Get-ChildItem -Recurse -Filter *.xml -ErrorAction SilentlyContinue", "Get-DomainUser -Identity <USER> -Properties samaccountname",
                  "Get-DomainUser -UACFilter PASSWD_NOTREQD", "Import-Module .\\PowerView.ps1", lang="powershell")
        self.good("Rubeus.exe asktgt /user:<USER> /rc4:<HASH> /ptt", lang="cmd")

    def test_things_a_help_screen_does_not_say(self):
        """False alarms found with the examples of other people. Each one works in the real tool."""
        self.good("john -format=NT hash.txt", "nmap -script vuln --disable-arp-ping <RHOST>", "masscan <SUBNET> --top-ports 100 --rate 1000",
                  "feroxbuster --url <URL> --extract-links", "certipy-ad req -u <USER> -debug", "tcpdump -D", "ssh -oPort=2222 <USER>@<RHOST>",
                  "bloodyAD --host [DC IP] -d DOMAIN -u user -p pass add uac user2 -f DONT_REQ_PREAUTH",
                  "bloodyAD --host <DC_IP> -u <USER> remove shadowCredentials <HOST>$ --key <key from previous output>",
                  "curl --include <URL>", "sqlmap -u <URL> --user-agent x", "sqlite3 -header -column a.db", "find / -perm -u=s -type f", "rsync -rtv --no-perms a b")

    def test_a_command_inside_another(self):
        for text, tools in (("find / -name x -exec stat -c %n {} \\;", ["find", "stat"]), ("ip netns exec blue nmap -sV <RHOST>", ["ip", "nmap"])):
            commands = shell.parse(text, "bash", 1)
            self.assertEqual([c.tool for c in commands], tools)
            self.assertEqual([DB.check(c).problems for c in commands], [[], []], text)

    def test_powershell_in_a_block_that_says_bash(self):
        doc = Document(b"```bash\nGet-ChildItem -Recurse | sort -Descending LastAccessTime\nwget <URL> -OutFile a.exe\n```\n")
        self.assertEqual([DB.check(c).problems for c in shell.commands_in(doc)], [[], [], []])

    def test_a_banner_is_not_a_command(self):
        self.assertEqual(check("Certipy v4.0.0 - by Oliver Lyak")[0], "unknown")

    def test_newer_versions_count_too(self):
        """The options of that Kali or the ones of the latest source code: only what is in neither is a mistake."""
        self.good("nxc ldap <DC_IP> -u <USER> -p x --targeted-kerberoast a.txt", "nxc ldap <DC_IP> -u <USER> -p x -M shadow-creds", "impacket-GetUserSPNs -no-rc4 x", "impacket-regsecrets -h")
        with tempfile.TemporaryDirectory() as folder:
            pathlib.Path(folder, "mine.json").write_text(json.dumps({"tools": {"nxc": DB.tools["nxc"]}}), encoding="utf-8")
            mine = HelpDB(folder)
            self.assertEqual(mine.check(shell.parse("nxc ldap <DC_IP> --targeted-kerberoast a.txt", "bash", 1)[0]).status, "problem")

    def test_one_dash_is_not_always_like_two(self):
        self.assertEqual(check("nxc smb <RHOST> -shares"), ("problem", [("option", "-shares")]))
        self.assertEqual(check("certipy-ad req --application-policies x")[0], "problem")

    def test_any_part_of_a_long_option_is_fine_for_argparse(self):
        self.good("nxc smb <RHOST> --share")

    def test_a_missing_subcommand_is_a_doubt_and_not_a_mistake(self):
        self.assertEqual(check("nxc <PROTO> <RHOST> --whatever")[0], "unknown")

    def test_tools_that_are_not_known(self):
        self.assertEqual(check("sometool --whatever")[0], "unknown")
        self.assertEqual(check("git log -x")[0], "system")

    def test_the_same_word_means_different_things_in_each_shell(self):
        self.assertEqual(check("wget -Uri <URL> -OutFile a.txt", "powershell"), ("ok", []))
        self.assertEqual(check("wget -OutFile a.txt")[0], "problem")

    def test_suggestions(self):
        result = DB.check(shell.parse("nxc smb <RHOST> --sessions", "bash", 1)[0])
        self.assertEqual(result.problems[0].near[0], "--reg-sessions")

    def test_an_option_that_is_accepted_and_does_nothing(self):
        """NetExec 1.4 kept --smb-sessions only to say that it was removed. The help screen does not tell."""
        self.assertEqual(check("nxc smb <RHOST> -u <USER> -p x --smb-sessions"), ("problem", [("retired", "--smb-sessions")]))
        self.assertEqual(check("netexec smb <RHOST> -u <USER> -p x --groups 'Domain Admins'")[0], "problem")
        self.assertEqual(check("nxc smb <RHOST> --shares --filter-shares READ")[0], "problem")
        self.good("nxc ldap <DC_IP> -u <USER> -p x --groups", "nxc smb <RHOST> -u <USER> -p x --reg-sessions", "nxc smb <RHOST> --shares read,write")
        self.assertNotEqual(check("crackmapexec smb <RHOST> -u <USER> -p x --groups")[0], "problem")
        for tool, options in DB.retired.items():            # what it recommends has to work
            for _, use in options.values():
                self.good(use if use.startswith("nxc") else f"{tool} <RHOST> -u <USER> -p x {use}")

    def test_retired_since_a_version(self):
        """--trusted-for-delegation works in the 1.5.1 that Kali has. In 1.6 it does not."""
        self.good("nxc ldap <DC_IP> -u <USER> -p x --trusted-for-delegation")
        self.assertEqual([at_least(*v) for v in (("1.5.1-0kali2", "1.4"), ("1.3.0", "1.4"), ("1.6.0", "1.6"), ("", "1.4"), (None, "1.4"))], [True, False, True, True, True])
        with tempfile.TemporaryDirectory() as folder:
            for version, status in (("1.6.0", "problem"), ("1.3.0", "ok")):
                pathlib.Path(folder, "mine.json").write_text(json.dumps({"tools": {"nxc": {**DB.tools["nxc"], "version": version}}}), encoding="utf-8")
                self.assertEqual(HelpDB(folder).check(shell.parse("nxc ldap <DC_IP> --trusted-for-delegation", "bash", 1)[0]).status, status)
                self.assertEqual(HelpDB(folder).check(shell.parse("nxc smb <DC_IP> --smb-sessions", "bash", 1)[0]).status, status)

    def test_mistakes_of_real_notes(self):
        """36 commands that earlier audits by a language model had passed as good."""
        from support import LEGEND, Notes, module
        data = json.loads((ROOT / "tests" / "real_mistakes.json").read_text(encoding="utf-8"))["commands"]
        self.assertEqual(len(data), 36)
        for case in data:
            with Notes(text=LEGEND + module(body=f"```{case['lang']}\n{case['command']}\n```")) as notes:
                found = {f.code for f in notes.check() if f.group in ("commands", "evidence")}
            got = "caught" if found - {"unverified"} else "doubted" if found else "passed"
            self.assertEqual(got, case["expect"], case["command"])


class HelpScreens(unittest.TestCase):
    def test_argparse(self):
        page = collect_help.parse_help("""usage: tool [-h] [-dc-ip ip] [-mode [{fast,slow}]] {scan,dump} ...
positional arguments:
  {scan,dump}
options:
  -h, --help       show this help
  -u, --user USER  account
  --tlsv1.2        version""")
        self.assertEqual(page["subcommands"], ["dump", "scan"])
        self.assertEqual(page["options"], ["--help", "--tlsv1.2", "--user", "-dc-ip", "-h", "-mode", "-u"])

    def test_cobra(self):
        page = collect_help.parse_help("Usage:\n  tool [command]\n\nAvailable Commands:\n  scan        Look around\n  version     Print it\n\nFlags:\n  -d, --domain string   The domain\n")
        self.assertEqual(page, {"options": ["--domain", "-d"], "subcommands": ["scan", "version"]})

    def test_joined_and_clustered_options(self):
        self.assertIn("-sA", collect_help.parse_help("  -sS/sT/sA: TCP SYN/Connect()/ACK scans")["options"])
        options = collect_help.parse_help("usage: ssh [-46AaC] [-p port]")["options"]
        self.assertEqual(options, ["-4", "-6", "-A", "-C", "-a", "-p"])
        self.assertEqual(collect_help.parse_help("--hc/hl/hw/hh N : Hide responses\n--[no-]update  Update")["options"], ["--hc", "--hh", "--hl", "--hw", "--no-update", "--update"])
        self.assertEqual(collect_help.parse_help("ip [ -br[ief] | -4 ]")["options"], ["-4", "-br", "-brief"])

    def test_linux_commands_are_not_the_windows_ones(self):
        self.assertEqual(DB.check(shell.parse("tree /f", "cmd", 1)[0]).status, "system")
        self.assertEqual(DB.check(shell.parse("tree --whatever", "bash", 1)[0]).status, "problem")
        self.assertEqual((DB.named("find"), DB.named("nmap")), (False, True))

    def test_words_with_hyphens_are_not_options(self):
        self.assertEqual(collect_help.parse_help("pass-the-hash and re-run - really")["options"], [])

    def test_it_only_accepts_names(self):
        for bad in ("; rm -rf /", "../x", "a b", "$(id)", "-x", ""):
            self.assertIsNone(collect_help.NAME.match(bad), bad)


if __name__ == "__main__":
    unittest.main()
