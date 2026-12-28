"""Each check, with something it must find and something it must leave alone."""
import json
import unittest

from support import LEGEND, ROOT, Notes, module
from misfirelib.notebook import write_json


class Case(unittest.TestCase):
    def codes(self, body="", **kw):
        with Notes(body, **kw) as notes:
            return notes.codes()

    def finds(self, code, *bodies, **kw):
        for body in bodies:
            self.assertIn(code, self.codes(body, **kw), body)

    def leaves(self, code, *bodies, **kw):
        for body in bodies:
            self.assertNotIn(code, self.codes(body, **kw), body)


class Format(Case):
    def test_a_correct_module_has_no_findings(self):
        self.assertEqual(self.codes("Text.\n\n```bash\nnmap -sV <RHOST>\n```\n\n| a | b |\n|---|---|\n| 1 | `x \\| y` |"), [])

    def test_fences(self):
        self.finds("fence-open", "```bash\nls")
        self.finds("fence-language", "```\nls\n```")

    def test_tables(self):
        self.finds("table", "| a | b |\n|---|---|\n| 1 |", "| a | b |\n|---|---|\n| 1 | x | y |")

    def test_headings_links_and_spaces(self):
        self.finds("heading", "#### Too deep")
        self.finds("empty-link", "[text]()", "[](https://example.com)")
        self.leaves("empty-link", "`[text]()`", "[a](b)", "![](image.png)")
        self.finds("spaces", "text ", "a\tb")

    def test_line_endings_and_bom(self):
        with Notes() as notes:
            notes.write((LEGEND + module()).replace("\n", "\r\n", 3))
            self.assertIn("newline", notes.codes())
            notes.write(b"\xef\xbb\xbf" + (LEGEND + module()).encode())
            self.assertIn("bom", notes.codes())

    def test_damaged_characters(self):
        self.finds("bad-character", "漢字", "contraseÃ±a", "a\ufffdb", "a\x07b", "a\u200bb", "ｆｕｌｌ")
        self.leaves("bad-character", "contraseña, ñu, café, «quotes», “quotes”, 10 €, → and —")

    def test_characters_that_break_a_command(self):
        for body in ("nmap –sV <RHOST>", "nmap\u00a0-sV <RHOST>", "echo “hi”", "nm\u200bap -sV <RHOST>"):
            self.finds("code-character", f"```bash\n{body}\n```")
        self.leaves("code-character", "```bash\nnmap -sV <RHOST>  # it’s “fine” – here\n```", "```text\n“output”\n```", "“prose” – fine")

    def test_numbering(self):
        for text in (module(1, 3) + module(3, 3), module(1, 2) + module(1, 2)):
            with Notes(text=LEGEND + text) as notes:
                self.assertIn("numbering", notes.codes())
        with Notes(text=LEGEND + module(1, 4), modules=3) as notes:
            self.assertIn("numbering", notes.codes())
        with Notes(text=LEGEND + module(2, 3), modules=3) as notes:   # written out of order: worth knowing, not a mistake
            self.assertEqual({f.severity for f in notes.check() if f.code == "numbering"}, {"S4"})

    def test_a_placeholder_out_of_code_disappears(self):
        self.finds("bare", "Log in as <USER> first.", "| a |\n|---|\n| <USER> |")
        self.leaves("bare", "Log in as `<USER>` first.", "```bash\nnmap <RHOST>\n```", "Written like \\<USER>.", "a <br> tag")

    def test_split_commands_depend_on_the_settings(self):
        body = "```bash\nnmap \\\n  -sV <RHOST>\n```"
        self.finds("split-command", body)
        self.leaves("split-command", body, format={"one_line_commands": False})


class Placeholders(Case):
    def test_undefined(self):
        self.finds("undefined", "```bash\nnmap <TARGET>\n```", "Use `<OTHER>`.")
        self.leaves("undefined", "```bash\nnmap <RHOST>\n```", "`<html>` and `<br>`", "```xml\n<Task></Task>\n```", "`output <SNIP>`")
        self.finds("name-style", "```bash\nssh <user>@<RHOST>\n```")
        self.leaves("name-style", "```html\n<user>\n```")

    def test_unused_ones_only_matter_at_the_end(self):
        body = "```bash\nnmap <RHOST>\n```"
        with Notes(text=LEGEND + module(1, 2, body), modules=2) as notes:
            self.assertNotIn("unused", {f.code for f in notes.check()})
        with Notes(text=LEGEND + module(1, 1, body), modules=1) as notes:
            found = [f for f in notes.check() if f.code == "unused"]
            self.assertEqual((len(found), found[0].values["n"]), (1, 4))

    def test_a_module_can_define_its_own(self):
        table = "| Placeholder | What it is | Format | Made-up example |\n|---|---|---|---|\n| `<MINE>` | x | text | `y` |\n"
        self.leaves("undefined", table + "\n`<MINE>`")
        with Notes(text=LEGEND + module(1, 2, table + "\n`<MINE>`") + module(2, 2, "`<MINE>`")) as notes:
            self.assertEqual([(f.code, f.module) for f in notes.check() if f.code == "undefined"], [("undefined", 2)])

    def test_defined_twice_names_and_examples(self):
        head = "| Placeholder | What it is | Format | Made-up example |\n|---|---|---|---|\n"
        self.finds("defined-twice", head + "| `<USER>` | x | text | `y` |")
        self.finds("name-style", head + "| `<my user>` | x | text | `y` |", "`<lower>`")
        self.finds("no-example", head + "| `<MINE>` | x | text | — |")

    def test_filling_them_in(self):
        self.finds("badly-filled", "```bash\nldapsearch -b 'DC=<DOMAIN_DN>'\n```", "```bash\nping <DOMAIN>.<DOMAIN>\n```")
        self.leaves("badly-filled", "```bash\nldapsearch -b '<DOMAIN_DN>'\n```", "```powershell\n1..10 | % { $_ }\n```", "```sql\nSELECT @@version\n```")


class Names(Case):
    def test_values_that_can_only_come_from_a_lab(self):
        self.finds("lab-address", "10.129.5.7", "S-1-5-21-1203991204-2482992733-3322511772-1106", "`3f421a50fb86b83a8b1d5cd654147156`", "orchard.local", "ana@orchard.lab", "on DC01")

    def test_values_that_mean_nothing(self):
        self.leaves("lab-address", "127.0.0.1 and 0.0.0.0", "255.255.255.0", "1.2.840.113556.1.4.803", "version 4.14.12", "me@example.com", "~/.local/bin", "MS17-010",
                    "aad3b435b51404eeaad3b435b51404ee", "SHA256", "`git@github.com:a/b`")

    def test_leftovers_of_the_exercise(self):
        self.finds("lab-exercise", "THM{not_a_real_one}", "Question 1: what is it?", "cat user.txt", "Hint: look closer")
        self.leaves("lab-exercise", "A question of time.", "`flag` is an option", "{braces}")

    def test_recorded_names_are_found_everywhere(self):
        bodies = ["Log in as Basil", "```bash\n# basil is first\nls\n```", "`<BASIL>`", "| a |\n|---|\n| basil |", "#### basil's machine", "```bash\nnmap basil.north\n```", "basil_admin"]
        for body in bodies:
            with Notes(body) as notes:
                nb = notes.notebook()
                with open(nb.path("words.json"), "w", encoding="utf-8") as f:
                    json.dump({"ok": [], "lab": ["basil"]}, f)
                self.assertIn("lab-name", notes.codes(), body)

    def test_a_course_can_be_called_like_its_lab(self):
        text = "# Orchard\n" + LEGEND.split("\n", 1)[1] + module(1, 1, "Notes of orchard.").replace("— Course", "— Orchard")
        with Notes(text=text, course="Orchard") as notes:
            write_json(notes.notebook().path("words.json"), {"ok": [], "lab": ["orchard"]})
            self.assertEqual([f.line for f in notes.check() if f.code == "lab-name"], [text.split("\n").index("Notes of orchard.") + 1])

    def test_odd_names_in_sentences(self):
        with Notes("The share HarvestPlans, the user basil.thyme and the server PLUM-DC.") as notes:
            found = next(f for f in notes.check() if f.code == "new-words")
            self.assertEqual(found.excerpt, "HarvestPlans basil.thyme PLUM-DC")
        with Notes("BloodHound and PowerView need no more than GenericWrite on Linux.") as notes:
            self.assertNotIn("new-words", {f.code for f in notes.check()})

    def test_part_of_a_word_is_not_a_name(self):
        with Notes("basilisk") as notes:
            with open(notes.notebook().path("words.json"), "w", encoding="utf-8") as f:
                json.dump({"ok": [], "lab": ["basil"]}, f)
            self.assertNotIn("lab-name", notes.codes())

    def test_every_unknown_word_is_listed_once(self):
        from misfirelib import words
        from misfirelib.checks import Checker
        body = "```bash\nsmbclient //<RHOST>/HarvestPlans -U svc_press  # like \"eagle\"\ncat newcreds.txt HarvestPlans\n```\n\nThe `Night Shift Team` group, and DC2 in the middle of a sentence."
        with Notes(body) as notes:
            checker = Checker(notes.notebook())
            found = words.inventory(checker.doc, checker.known_here, 1)
        self.assertLessEqual({"HarvestPlans", "svc_press", "eagle", "Night Shift Team", "newcreds.txt", "DC2"} - {"DC2"}, set(found))
        self.assertEqual(found["HarvestPlans"]["count"], 2)

    def test_the_examples_of_the_legend_use_reserved_addresses(self):
        bad = LEGEND.replace("192.0.2.40", "10.10.10.10")
        with Notes(text=bad + module()) as notes:
            self.assertIn("lab-address", notes.codes())


class Judgement(Case):
    def test_dangerous_commands(self):
        for command in ("bloodyAD --host <RHOST> -d <DOMAIN> -u <USER> -p '<PASS>' remove object <USER> servicePrincipalName", "sudo userdel <USER>", "rm -rf /", "net user <USER> /delete"):
            self.finds("risky", f"```bash\n{command}\n```")
        self.leaves("risky", "```bash\nsudo gpasswd -d <USER> backup\nrm -rf /tmp/work\n```", "```cmd\nnet localgroup Administrators <USER> /delete\n```", "Never use `remove object`.")

    def test_options_that_changed_their_meaning(self):
        self.finds("risky", "```bash\ngobuster dns -d <DOMAIN> -w names.txt\n```", "```bash\nhashcat -m 1000 <HASH_FILE> words.txt -r rules/best64.rule\n```")
        self.leaves("risky", "```bash\ngobuster dns --domain <DOMAIN> -w names.txt -d 200ms\n```")

    def test_a_clear_with_its_condition_is_fine(self):
        command = "Set-DomainObject -Identity <USER> -Clear serviceprincipalname"
        self.finds("risky", f"```powershell\n{command}\n```", f"```powershell\n# Clean-up\n{command}\n```")
        self.leaves("risky", f"```powershell\n# Clean-up, if the account had no SPN before\n{command}\n```", f"```powershell\n{command}  # si no tenía ninguno\n```")
        self.finds("risky", "```bash\n# the group had no members\nsudo userdel <USER>\n```")

    def test_the_old_tool_only_in_an_annex(self):
        command = "```bash\ncrackmapexec smb <RHOST>\n```"
        self.finds("alternative", command)
        self.leaves("alternative", "### 1. A\n\n#### Annex A — Old tool\n\n" + command, "### 1. A\n\n#### Anexo A\n\n" + command)

    def test_evidence_and_labels(self):
        command = "```bash\nstillctl export --to /tmp/x\n```"
        self.finds("unverified", command)
        self.leaves("unverified", command + "\n\n> **Unverified:** never run.", command + "\n\n> **Sin verificar:** no se ha ejecutado.",
                    "### 1. A\n\n> **Unverified:** nothing here was run.\n\nText\n\n" + command, "```bash\nnmap -sV <RHOST>\n```", "```bash\nls -la\n```")

    def test_a_label_covers_its_section_and_no_more(self):
        command = "```bash\nstillctl export --to /tmp/x\n```\n"
        body = f"### 1. A\n\n> **Unverified:** not run.\n\nText\n\nText\n\nText\n\n{command}\n### 2. B\n\nText\n\n{command.replace('export', 'import --all')}"
        with Notes(body) as notes:
            self.assertEqual([f.excerpt for f in notes.check() if f.code == "unverified"], ["stillctl import --all --to /tmp/x"])


class Example(unittest.TestCase):
    """The made-up course of the repository."""
    def notebook(self, name):
        from misfirelib.checks import Checker
        from misfirelib.notebook import Notebook
        return Checker(Notebook.open(None, str(ROOT / "examples" / "orchard" / name))).run()

    def test_the_clean_notes_are_clean(self):
        self.assertEqual([(f.code, f.line, f.excerpt) for f in self.notebook("clean")], [])

    def test_every_mistake_for_the_program_is_found_and_nothing_else(self):
        planted = json.loads((ROOT / "examples" / "orchard" / "planted.json").read_text(encoding="utf-8"))
        text = (ROOT / "examples" / "orchard" / "planted" / "orchard.md").read_text(encoding="utf-8").split("\n")
        found = self.notebook("planted")
        explained = set()
        for mistake in (m for m in planted if m["finder"] == "program"):
            hits = [f for f in found if f.code == mistake["check"]]
            if mistake["new"]:
                added = {line.strip() for line in mistake["new"].split("\n") if line.strip() and line.strip() not in mistake["old"]}
                hits = [f for f in hits if any(a.strip("`") in " ".join(text[f.line - 1].split()) or a.strip("`") in text[f.line - 1] for a in added)]
            self.assertTrue(hits, f"{mistake['id']}: {mistake['en']}")
            explained |= {f.line for f in hits}
        self.assertEqual([(f.code, f.line) for f in found if f.line not in explained], [])

    def test_planted_is_up_to_date(self):
        import subprocess
        import sys
        self.assertEqual(subprocess.run([sys.executable, str(ROOT / "examples" / "orchard" / "plant.py"), "--check"], capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
