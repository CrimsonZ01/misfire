"""The material of the course, the command line and the plugin as a whole."""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

from support import LEGEND, ROOT, SCRIPTS, Notes, module
from misfirelib.sources import Material, Source

NUMBERED = "# Section\n\nTheory.\n\n```bash\nnmap -sV 1\n```\n\n# A long title for the writeup\n\n> Module: x\n> Notes: y\n\n---\n\n## 1. {goal}\n\n> Question\n\n## 2. {steps}\n\n```bash\nnmap -sC 1\n```\n\n```text\nopen\n```\n\n```bash\nnmap -A 1\n```\n\nRepresentative output:\n\n```text\nopen\n```\n\n```bash\nnmap -O 1\n```\n\nDone.\n"


class Writeups(unittest.TestCase):
    def start(self, text, rule="auto"):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "s.md")
            pathlib.Path(path).write_text(text, encoding="utf-8")
            source = Source(path, "section", rule)
            return source.writeup and source.doc.line(source.writeup), source

    def test_three_ways_of_writing_them(self):
        for goal, steps in (("Objetivo", "Procedimiento"), ("Objective", "Procedure")):
            self.assertEqual(self.start(NUMBERED.format(goal=goal, steps=steps))[0], "# A long title for the writeup")
        self.assertEqual(self.start("# S\n\nTheory\n\n# Course\n\n## Lab — Writeup\n\n### Objetivo\n\nx\n\n### Paso a paso\n")[0], "# Course")
        self.assertEqual(self.start("# S\n\nTheory\n\n# Writeup — Lab\n\n**Target:** x\n\n## 1. Access\n")[0], "# Writeup — Lab")
        self.assertEqual(self.start("# S\n\nTheory\n\n# S (solved)\n\ntext\n\n## 1. Access\n")[0], "# S (solved)")

    def test_a_section_without_one(self):
        self.assertIsNone(self.start("# S\n\n## Objectives of the attacker\n\n## Tools\n")[0])

    def test_the_rule_can_be_changed(self):
        self.assertEqual(self.start("# S\n\n## My solution\n", "^my solution")[0], "## My solution")

    def test_what_was_really_run(self):
        _, source = self.start(NUMBERED.format(goal="Objective", steps="Procedure"))
        self.assertEqual([(c.raw, proof) for c, proof in source.commands()],
                         [("nmap -sV 1", "no-output"), ("nmap -sC 1", "ran"), ("nmap -A 1", "no-output"), ("nmap -O 1", "no-output")])


class Folders(unittest.TestCase):
    def test_everything_is_found_by_its_name(self):
        files = {"01_First/01_One.md": "# One\n", "01_First/10_Ten.md": "# Ten\n", "01_First/2_Two.md": "# Two\n", "01_First/99_Module Walkthrough.md": "# W\n",
                 "01_First/PROMPT notes.md": "# no\n", "00_Cheatsheets/01_First.md": "# C\n", "10_Tenth/01_X.md": "# X\n"}
        with Notes(material=files) as notes:
            m = Material(notes.notebook(), 1)
            self.assertEqual([s.name for s in m.sections], ["01_One.md", "2_Two.md", "10_Ten.md"])
            self.assertEqual((m.walkthrough.name, m.cheatsheet.name), ("99_Module Walkthrough.md", "01_First.md"))
            self.assertEqual([s.name for s in Material(notes.notebook(), 10).sections], ["01_X.md"])

    def test_a_missing_module_is_explained(self):
        from misfirelib.notebook import MisfireError
        with Notes(material={"01_First/01_One.md": "x"}) as notes:
            with self.assertRaisesRegex(MisfireError, "Folders there: 01_First"):
                Material(notes.notebook(), 7)


class CommandLine(unittest.TestCase):
    def run_it(self, *args, cwd=None):
        done = subprocess.run([sys.executable, str(SCRIPTS / "misfire.py"), *args], capture_output=True, cwd=cwd, timeout=120)
        return done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8")

    def test_from_nothing_to_a_protected_module(self):
        with tempfile.TemporaryDirectory() as folder:
            for lang, title in (("es", "Leyenda de placeholders"), ("en", "Placeholder legend")):
                code, out, err = self.run_it("init", "--document", f"{lang}.md", "--name", lang, "--language", lang, "--modules", "2", cwd=folder)
                self.assertEqual((code, json.loads(out)["legend_entries"] > 25), (0, True), err)
                text = pathlib.Path(folder, f"{lang}.md").read_text(encoding="utf-8")
                self.assertIn(title, text)
                code, out, _ = self.run_it("check", "--notebook", lang, "--json", cwd=folder)
                self.assertEqual({f["check"] for f in json.loads(out)["findings"]} - {"unused"}, set(), "the legend that is created has to be right")
            self.assertEqual(self.run_it("status", cwd=folder)[0], 2)       # two notebooks: it asks which one
            path = pathlib.Path(folder, "en.md")
            path.write_bytes((path.read_text(encoding="utf-8") + "\n---\n\n" + module(1, 2, "Text.")).encode("utf-8"))
            self.assertEqual(self.run_it("--notebook", "en", "close", "1", cwd=folder)[0], 1)
            self.assertEqual(self.run_it("close", "1", "--without-audit", "old", "--notebook", "en", cwd=folder)[0], 0)
            code, out, _ = self.run_it("status", "--notebook", "en", "--json", cwd=folder)
            self.assertEqual([m["state"] for m in json.loads(out)["modules"]], ["closed", "pending"])
            code, out, _ = self.run_it("backup", "--notebook", "en", cwd=folder)
            self.assertIn("SHA-256", out)
            path.write_bytes((path.read_text(encoding="utf-8") + "\nmore\n").encode("utf-8"))
            self.assertEqual(self.run_it("compare", "--notebook", "en", cwd=folder)[0], 0)
            self.assertEqual(self.run_it("report", "--notebook", "en", cwd=folder)[0], 0)

    def test_an_existing_file_is_not_touched(self):
        with tempfile.TemporaryDirectory() as folder:
            data = b"\xef\xbb\xbf" + (LEGEND + module(1, 3, "Text.")).replace("\n", "\r\n").encode()
            pathlib.Path(folder, "mine.md").write_bytes(data)
            code, out, _ = self.run_it("init", "--document", "mine.md", cwd=folder)
            info = json.loads(out)
            self.assertEqual((info["format"]["bom"], info["format"]["newline"], info["modules_found"]), (True, "crlf", 1))
            self.assertEqual(pathlib.Path(folder, "mine.md").read_bytes(), data)
            self.assertEqual(json.loads(pathlib.Path(folder, ".misfire", "mine", "config.json").read_text(encoding="utf-8"))["modules"], 3)
            self.assertIn("*", pathlib.Path(folder, ".misfire", ".gitignore").read_text(encoding="utf-8"))

    def test_nothing_lost_and_only_names_changed(self):
        with Notes("```bash\nnmap -sV <RHOST>\nnmap -O <RHOST>\n```\n\nText.") as notes:
            self.run_it("backup", cwd=notes.root)
            notes.write(notes.read().replace("nmap -O <RHOST>\n", ""))
            code, out, _ = self.run_it("compare", cwd=notes.root)
            self.assertEqual((code, "nmap -O" in out), (1, True))
        with Notes("```bash\nnmap -sV <RHOST>\n```\n\nText.") as notes:
            self.run_it("backup", cwd=notes.root)
            notes.write(notes.read().replace("nmap -sV <RHOST>", "nmap -sV <TARGET_IP>"))
            self.assertEqual(self.run_it("placeholders", "compare", cwd=notes.root)[0], 0)
            notes.write(notes.read().replace("Text.", "Words."))
            self.assertEqual(self.run_it("placeholders", "compare", cwd=notes.root)[0], 1)
            code, out, _ = self.run_it("placeholders", "inventory", cwd=notes.root)
            info = json.loads(out)
            self.assertEqual(info["appearances"], info["second_count"])

    def test_a_changed_value_is_not_the_same_command(self):
        with Notes("```bash\nhashcat -m 13100 <HASH_FILE>\n```") as notes:
            self.run_it("backup", cwd=notes.root)
            notes.write(notes.read().replace("13100", "18200"))
            code, out, _ = self.run_it("compare", cwd=notes.root)
            self.assertEqual((code, "hashcat -m 13100" in out), (0, True))

    def test_the_coverage_table_starts_with_every_heading(self):
        files = {"01_One/01_Shares.md": "# Shares\n\nText.\n\n## Reading, and leaving\n\nText.\n\n# Writeup\n\n## 1. Goal\n\n## Step 1 — Look\n\nText.\n", "01_One/02_Plain.md": "Just text.\n"}
        with Notes("Text.", material=files) as notes:
            path = pathlib.Path(notes.root, ".misfire", "test", "coverage", "01.csv")
            self.assertEqual(self.run_it("coverage", "1", cwd=notes.root)[0], 0)
            rows = [line.split(",pending")[0] for line in path.read_text(encoding="utf-8").splitlines()[1:]]
            self.assertEqual(rows, ["01_Shares.md,Shares,theory,,", '01_Shares.md,"Reading, and leaving",theory,,', "01_Shares.md,Writeup,writeup,,",
                                    "01_Shares.md,Step 1 — Look,writeup,,", "02_Plain.md,,theory,,"])
            filled = path.read_text(encoding="utf-8").replace("Shares,theory,,,pending", "Shares,theory,Text,main,integrated")
            path.write_text(filled, encoding="utf-8")
            self.assertIn("0 rows added", self.run_it("coverage", "1", cwd=notes.root)[1])
            self.assertEqual(path.read_text(encoding="utf-8"), filled)

    def test_a_summary_by_module(self):
        with Notes("```bash\nnxc smb <RHOST> --sessions\n```") as notes:
            code, out, _ = self.run_it("check", "--summary", cwd=notes.root)
            self.assertEqual((code, len(out.strip().split("\n"))), (0, 2))

    def test_clear_messages_instead_of_crashes(self):
        with tempfile.TemporaryDirectory() as folder:
            code, _, err = self.run_it("status", cwd=folder)
            self.assertEqual((code, "/misfire:setup" in err, "Traceback" in err), (2, True, False))
        with Notes() as notes:
            for args in (("close", "9"), ("sources", "1"), ("reopen", "1", "--reason", "x"), ("accept", "nope", "--reason", "x"), ("words", "--trust", "a-b")):
                code, _, err = self.run_it(*args, cwd=notes.root)
                self.assertEqual((code, "Traceback" in err), (2, False), args)


class Plugin(unittest.TestCase):
    def test_versions_agree(self):
        manifest = json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertIn(f"## {manifest['version']}", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_the_documents_give_the_right_numbers(self):
        from misfirelib.helpdb import HelpDB
        db = HelpDB()
        for name in ("README.md", "README.es.md", "docs/en/guide.md", "docs/es/guia.md"):
            page = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn(f"{len(db.tools)} {'tools' if '.es' not in name and '/es/' not in name else 'herramientas'}", page, name)
        for name in ("README.md", "README.es.md"):
            self.assertIn(f"{len(db.cmdlets)} ", (ROOT / name).read_text(encoding="utf-8"))

    def test_the_links_between_documents_work(self):
        for page in [ROOT / "README.md", ROOT / "README.es.md", ROOT / "plugin" / "README.md", *(ROOT / "docs").rglob("*.md")]:
            text = page.read_text(encoding="utf-8")
            for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)|(?:src|srcset|href)=\"([^\"#]+)\"", text):
                target = target[0] or target[1]
                if target and not target.startswith("http"):
                    self.assertTrue((page.parent / target).exists(), f"{page.name}: {target}")

    def test_every_file_the_skills_mention_exists(self):
        pages = list((ROOT / "plugin" / "skills").glob("*/SKILL.md"))
        self.assertEqual(sorted(p.parent.name for p in pages), ["audit", "clean", "placeholders", "setup", "write"])
        for page in pages:
            text = page.read_text(encoding="utf-8")
            for name in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)", text):
                self.assertTrue((ROOT / "plugin" / name).exists(), f"{page.parent.name}: {name}")

    def test_every_command_the_skills_mention_exists(self):
        from misfirelib.cli import parser
        known = set(next(a for a in parser()._actions if a.dest == "action").choices)
        for page in (ROOT / "plugin").rglob("*.md"):
            for name in re.findall(r"`misfire ([a-z]+)\b", page.read_text(encoding="utf-8")):
                self.assertIn(name, known, page.name)

    def test_a_person_has_to_approve_what_opens_doors(self):
        for page in (ROOT / "plugin" / "skills").glob("*/SKILL.md"):
            allowed = re.search(r"^allowed-tools: (.*)$", page.read_text(encoding="utf-8"), re.M).group(1)
            for risky in ("close", "reopen", "accept", "evidence", "Write", "Edit", "placeholders apply", r"placeholders \*"):
                self.assertNotRegex(allowed, rf"\b{risky}(?!\w)", page.parent.name)

    def test_the_reviewer_can_only_read(self):
        head = (ROOT / "plugin" / "agents" / "reviewer.md").read_text(encoding="utf-8").split("---")[1]
        self.assertEqual(re.search(r"^tools: (.*)$", head, re.M).group(1), "Read, Grep, Glob")

    def test_nothing_from_a_training_platform_got_in(self):
        """The example is made up. No solutions, flags or names of real courses."""
        names = re.compile("|".join(["inlane" + "freight", r"HTB\{\w{6,}", "academy_" + "student", "logis" + r"tics\.htb", "htb-stu" + "dent"]), re.I)
        for path in ROOT.rglob("*"):
            if path.is_file() and ".git" not in path.parts and path.suffix in (".md", ".py", ".json", ".csv", ".html", ".js", ".txt", ".yml", ".ps1", ".sh"):
                self.assertIsNone(names.search(path.read_text(encoding="utf-8", errors="replace")), path)

    def test_it_can_be_installed_everywhere(self):
        self.assertFalse((ROOT / "plugin" / "bin").exists())    # claude.ai refuses plugins with that folder
        for path in (ROOT / "plugin").rglob("*"):
            if path.is_file() and path.suffix != ".png":
                self.assertLess(path.stat().st_size, 256 * 1024, path)


if __name__ == "__main__":
    unittest.main()
