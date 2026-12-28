"""Closing, reopening and protecting modules, and the reports."""
import base64
import csv
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import unittest

from support import LEGEND, ROOT, SCRIPTS, Notes, module
from misfirelib import ledger, report
from misfirelib.notebook import MisfireError

GOOD = "Text.\n\n```bash\nnmap -sV <RHOST>\n```\n\nUse `<USER>`, `<PASS>`, `<DOMAIN>` and `<DOMAIN_DN>`."
MATERIAL = {"01_First/01_One.md": "# One\n\nTheory.\n"}


def cover(notes, number=1, status="integrated", target=""):
    nb = notes.notebook()
    os.makedirs(nb.path("coverage"), exist_ok=True)
    with open(nb.path("coverage", f"{number:02d}.csv"), "w", encoding="utf-8", newline="") as f:
        out = csv.writer(f)
        out.writerow(["file", "heading", "kind", "target", "role", "status", "note"])
        out.writerow(["01_One.md", "One", "theory", target, "main", status, ""])


def ready(notes):
    cover(notes)
    ledger.record_review(notes.notebook(), 1, {"mode": "light", "findings": []})


class Closing(unittest.TestCase):
    def test_a_module_with_everything_right_is_closed(self):
        with Notes(GOOD, material=MATERIAL) as notes:
            ready(notes)
            done, gates, _ = ledger.close(notes.notebook(), 1)
            self.assertTrue(done, gates)
            self.assertEqual(notes.notebook().status(1), "closed")

    def test_each_gate_can_stop_it(self):
        def gate(name, prepare, body=GOOD):
            with Notes(body, material=MATERIAL) as notes:
                ready(notes)
                prepare(notes)
                done, gates, _ = ledger.close(notes.notebook(), 1)
                self.assertFalse(done, name)
                self.assertNotEqual(gates[name][0], "passed", name)
                self.assertEqual(notes.notebook().status(1) == "closed", False)
        gate("commands", lambda n: None, GOOD + "\n\n```bash\nnxc smb <RHOST> --sessions\n```")
        gate("evidence", lambda n: None, GOOD + "\n\n```bash\nstillctl export --all\n```")
        gate("placeholders", lambda n: None, GOOD + " `<OTHER>`")
        gate("names", lambda n: None, GOOD + " 10.129.5.7")
        gate("names", lambda n: None, GOOD + " `HarvestPlans`")
        gate("format", lambda n: None, GOOD + "\n\n```bash\nls")
        gate("coverage", lambda n: cover(n, status="gap"))
        gate("coverage", lambda n: cover(n, status="pending"))
        gate("coverage", lambda n: cover(n, target="a heading that is not there"))
        gate("coverage", lambda n: os.remove(n.notebook().path("coverage", "01.csv")))
        gate("review", lambda n: os.remove(n.notebook().path("review", "01.json")))
        gate("review", lambda n: ledger.record_review(n.notebook(), 1, {"findings": [{"severity": "S2", "what": "x", "status": "open"}]}))

    def test_one_more_edit_makes_the_review_old(self):
        with Notes(GOOD, material=MATERIAL) as notes:
            ready(notes)
            notes.write(notes.read().replace("Text.", "Another text."))
            self.assertEqual(ledger.close(notes.notebook(), 1)[1]["review"][0], "waiting")

    def test_without_a_writeup_it_can_still_be_closed(self):
        with Notes(GOOD, material=MATERIAL) as notes:
            ready(notes)
            cover(notes, status="no-writeup")
            self.assertTrue(ledger.close(notes.notebook(), 1)[0])

    def test_protected_without_an_audit_it_says_so(self):
        with Notes(GOOD + " 10.129.5.7") as notes:
            self.assertTrue(ledger.close(notes.notebook(), 1, "old notes")[0])
            nb = notes.notebook()
            self.assertEqual((nb.status(1), nb.state()["closed"]["1"]["audited"]), ("closed", False))
            data = report.write(nb, os.path.join(notes.root, "r.html"))
            self.assertEqual(data["modules"][-1]["stateName"], "closed, not audited")

    def test_a_change_from_outside_is_noticed(self):
        with Notes(text=LEGEND + module(1, 2, GOOD) + "\n---\n\n" + module(2, 2, "Two.")) as notes:
            ledger.close(notes.notebook(), 1, "test")
            notes.write(notes.read().replace("Two.", "Second."))
            self.assertEqual(notes.notebook().status(1), "closed")
            notes.write(notes.read().replace("nmap -sV", "nmap -sC"))
            self.assertEqual(notes.notebook().status(1), "changed")
            self.assertIn("closed-changed", notes.codes(2))

    def test_reopening_needs_a_reason_and_is_written_down(self):
        with Notes(GOOD) as notes:
            ledger.close(notes.notebook(), 1, "test")
            with self.assertRaises(MisfireError):
                ledger.reopen(notes.notebook(), 1, "  ")
            ledger.reopen(notes.notebook(), 1, "the user asked")
            self.assertEqual([(e["event"], e["detail"]) for e in notes.notebook().state()["log"]], [("closed without audit", "test"), ("reopened", "the user asked")])

    def test_accepting_a_finding(self):
        with Notes(GOOD + "\n\n```bash\nnxc smb <RHOST> --sessions\n```") as notes:
            finding = next(f for f in notes.check() if f.code == "option")
            with self.assertRaises(MisfireError):
                ledger.accept(notes.notebook(), [finding.id], "")
            with self.assertRaises(MisfireError):
                ledger.accept(notes.notebook(), ["00000000"], "because")
            ledger.accept(notes.notebook(), [finding.id], "an old version on purpose")
            again = next(f for f in notes.check() if f.code == "option")
            self.assertEqual(again.accepted, "an old version on purpose")

    def test_a_review_has_to_be_well_formed(self):
        with Notes(GOOD) as notes:
            for bad in ({}, {"findings": [{"severity": "S9", "what": "x"}]}, {"findings": [{"severity": "S1"}]}, {"findings": [{"severity": "S1", "what": "x", "status": "rejected"}]}):
                with self.assertRaises(MisfireError):
                    ledger.record_review(notes.notebook(), 1, bad)

    def test_evidence_covers_the_same_kind_of_command(self):
        with Notes("```bash\nstillctl export --to /tmp/a\n```") as notes:
            self.assertIn("unverified", notes.codes())
            ledger.add_evidence(notes.notebook(), "stillctl export --to /tmp/other", "bash", "https://example.com/manual")
            self.assertNotIn("unverified", notes.codes())


class Guard(unittest.TestCase):
    def event(self, notes, tool="Edit", path=None, **data):
        return {"tool_name": tool, "cwd": notes.root, "tool_input": {"file_path": path or notes.path, **data}}

    def notes(self):
        notes = Notes(text=LEGEND + module(1, 2, "One.") + "\n---\n\n" + module(2, 2, "Two."))
        ledger.close(notes.notebook(), 1, "test")
        return notes

    def test_it_stops_changes_to_a_closed_module_and_only_those(self):
        with self.notes() as notes:
            self.assertIn("Closed module: 1", ledger.guard(self.event(notes, old_string="One.", new_string="1.")))
            self.assertIsNone(ledger.guard(self.event(notes, old_string="Two.", new_string="2.")))
            self.assertIn("Closed module", ledger.guard(self.event(notes, "Write", content="# Empty\n")))
            self.assertIsNone(ledger.guard(self.event(notes, "Write", content=notes.read() + "\nmore\n")))
            self.assertIn("Closed module", ledger.guard(self.event(notes, "MultiEdit", edits=[{"old_string": "Two.", "new_string": "2."}, {"old_string": "One.", "new_string": "1."}])))
            self.assertIn("Closed module", ledger.guard(self.event(notes, old_string="Module", new_string="Mod", replace_all=True)))

    def test_its_own_records_cannot_be_edited_by_hand(self):
        with self.notes() as notes:
            for name in ("state.json", "accepted.json"):
                self.assertIn("own record", ledger.guard(self.event(notes, path=notes.notebook().path(name), old_string="a", new_string="b")))

    def test_it_ignores_everything_else(self):
        with self.notes() as notes:
            other = os.path.join(notes.root, "other.md")
            self.assertIsNone(ledger.guard(self.event(notes, path=other, old_string="One.", new_string="x")))
            self.assertIsNone(ledger.guard(self.event(notes, "Read")))
            self.assertIsNone(ledger.guard({"tool_name": "Edit"}))
            self.assertIsNone(ledger.guard(self.event(notes, path=str(ROOT / "README.md"), old_string="a", new_string="b")))

    @unittest.skipUnless(shutil.which("sh"), "needs sh")
    def test_the_hook_from_end_to_end(self):
        hook = json.loads((ROOT / "plugin" / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]["hooks"][0]
        self.assertEqual(hook["onFailure"], "continue")
        script = str(ROOT / "plugin" / "hooks" / "guard.sh").replace("\\", "/")
        run = lambda event: subprocess.run(["sh", script], input=json.dumps(event).encode(), capture_output=True, timeout=60)
        with self.notes() as notes:
            stopped = run(self.event(notes, old_string="One.", new_string="1."))
            answer = json.loads(stopped.stdout)["hookSpecificOutput"]
            self.assertEqual((stopped.returncode, answer["permissionDecision"]), (0, "deny"))
            for event in (self.event(notes, old_string="Two.", new_string="2."), self.event(notes, path="x.py", old_string="a", new_string="b")):
                self.assertEqual((run(event).returncode, run(event).stdout), (0, b""))
        self.assertEqual(subprocess.run(["sh", script], input=b"not json .md\"", capture_output=True, timeout=60).returncode, 0)


class Report(unittest.TestCase):
    def test_notes_cannot_inject_anything(self):
        evil = "```bash\nnxc smb <RHOST> --sessions '</script><script>alert(1)</script><img src=x onerror=alert(2)>'\n```"
        with Notes(evil, course='</title><script>alert(3)</script>') as notes:
            path = os.path.join(notes.root, "report.html")
            data = report.write(notes.notebook(), path)
            with open(path, encoding="utf-8") as f:
                page = f.read()
        self.assertEqual(page.count("<script"), 2)          # the data and the program, nothing else
        self.assertNotIn("<img", page)
        block = re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S).group(1)
        self.assertNotIn("<", block)
        self.assertEqual(json.loads(block)["findings"], data["findings"])

    def test_its_policy_allows_only_its_own_style_and_script(self):
        with Notes(GOOD) as notes:
            path = os.path.join(notes.root, "report.html")
            report.write(notes.notebook(), path, "es")
            with open(path, encoding="utf-8") as f:
                page = f.read()
        policy = html.unescape(re.search(r'Content-Security-Policy" content="([^"]+)"', page).group(1))
        digest = lambda s: "sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()
        self.assertIn(digest(re.search(r"<style>(.*?)</style>", page, re.S).group(1)), policy)
        self.assertIn(digest(re.search(r"<script>(.*?)</script>", page, re.S).group(1)), policy)
        self.assertTrue(policy.startswith("default-src 'none'"))
        self.assertNotIn("unsafe", policy)
        self.assertIsNone(re.search(r'(?:src|href)="(?!#)', page))
        self.assertIn('lang="es"', page)

    def test_both_languages_have_every_text(self):
        from misfirelib import text
        for table in (report.SAY, report.NAMES, report.GATES, text.WORDS, text.GROUPS):
            for key, pair in table.items():
                self.assertEqual(len([p for p in pair if p]), 2, key)
        for code, (group, severity, en, es) in text.CHECKS.items():
            self.assertEqual(set(re.findall(r"{(\w+)}", en)), set(re.findall(r"{(\w+)}", es)), code)
            self.assertIn(group, text.GROUPS)


if __name__ == "__main__":
    unittest.main()
