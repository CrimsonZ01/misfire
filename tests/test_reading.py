"""Reading the notes: structure, legends and the commands inside them."""
import unittest

from support import LEGEND, module
from misfirelib import shell
from misfirelib.document import Document, split_row


def commands(text, lang="bash"):
    return shell.parse(text, lang, 1)


def tools(text, lang="bash"):
    return [c.tool for c in commands(text, lang)]


class Structure(unittest.TestCase):
    def test_modules_in_both_languages(self):
        doc = Document("## Uno\n\n> Módulo 1/2 — Curso\n\ntexto\n\n---\n\n## Two\n\n> Module 2/2 — Course\n\ntext\n")
        self.assertEqual([(m.number, m.total, m.title, m.start, m.end) for m in doc.modules], [(1, 2, "Uno", 1, 5), (2, 2, "Two", 9, 13)])

    def test_adding_a_module_does_not_change_the_previous_one(self):
        one = Document(LEGEND + module(1, 2, "text"))
        two = Document(LEGEND + module(1, 2, "text") + "\n---\n\n" + module(2, 2, "more"))
        self.assertEqual(one.module_hash(one.module(1)), two.module_hash(two.module(1)))

    def test_line_endings_do_not_change_the_fingerprint(self):
        a = Document(LEGEND + module(body="text"))
        b = Document(b"\xef\xbb\xbf" + (LEGEND + module(body="text")).replace("\n", "\r\n").encode())
        self.assertEqual(a.module_hash(a.module(1)), b.module_hash(b.module(1)))
        self.assertTrue(b.bom and b.crlf and not b.lf)

    def test_a_word_changed_changes_the_fingerprint(self):
        a, b = Document(LEGEND + module(body="text")), Document(LEGEND + module(body="Text"))
        self.assertNotEqual(a.module_hash(a.module(1)), b.module_hash(b.module(1)))

    def test_legend(self):
        doc = Document(LEGEND + module())
        self.assertEqual([(e.name, e.scope, e.example) for e in doc.legend][:2], [("DOMAIN", 0, "north.example"), ("DOMAIN_DN", 0, "DC=north,DC=example")])

    def test_a_pipe_can_be_escaped(self):
        self.assertEqual(split_row(r"| `a \| b` | c |"), [r"`a \| b`", "c"])

    def test_headings_inside_code_are_not_headings(self):
        doc = Document("# A\n\n```bash\n# comment\n```\n")
        self.assertEqual([h[2] for h in doc.headings], ["A"])

    def test_longer_fences_hold_shorter_ones(self):
        doc = Document("````markdown\n```bash\nls\n```\n````\n")
        self.assertEqual([(f.start, f.end, f.lang) for f in doc.fences], [(1, 5, "markdown")])


class Commands(unittest.TestCase):
    def test_placeholders_are_words_and_not_redirections(self):
        c = commands("nxc smb <RHOST> -u <USER> -p '<PASS>' --shares")[0]
        self.assertEqual((c.tool, c.options()), ("nxc", [("-u", "<USER>"), ("-p", "<PASS>"), ("--shares", None)]))

    def test_what_goes_before_the_tool(self):
        for text in ("sudo nmap -p- <RHOST>", "sudo -u root nmap <RHOST>", "proxychains4 -q nmap <RHOST>", "KRB5CCNAME=x.ccache nmap <RHOST>",
                     "timeout 30 nmap <RHOST>", "faketime -f '+7h' nmap <RHOST>", "/usr/bin/nmap <RHOST>", "env A=1 nmap <RHOST>"):
            self.assertEqual(tools(text), ["nmap"], text)

    def test_pipes_lists_and_nested_commands(self):
        self.assertEqual(tools("a1 -x | b1 && c1 ; d1 $(e1 -y)"), ["a1", "b1", "c1", "d1", "e1"])
        self.assertEqual(tools('bash -c "nmap <RHOST>"'), ["nmap"])

    def test_comments_and_here_documents(self):
        self.assertEqual(tools("# nmap\ncat > f <<'EOF'\nnmap -x\nEOF\nls -la # nmap"), ["cat", "ls"])

    def test_lines_after_a_here_document_keep_their_number(self):
        self.assertEqual([c.line for c in commands("cat > f <<'EOF'\none\ntwo\nEOF\nls -l")], [1, 5])

    def test_continued_lines(self):
        c = commands("nmap \\\n -sV \\\n <RHOST>")
        self.assertEqual((len(c), c[0].joined, c[0].options()), (1, True, [("-sV", "<RHOST>")]))

    def test_powershell(self):
        text = "$x = Get-ADUser -Identity <USER> | Where-Object { $_.Name -eq 'a' }\n& .\\Rubeus.exe klist /nowrap # Get-Help"
        self.assertEqual(tools(text, "powershell"), ["Get-ADUser", "Where-Object", "Rubeus"])

    def test_cmd(self):
        self.assertEqual(tools("REM net user\nnet user <USER> /add & whoami /all", "cmd"), ["net", "whoami"])

    def test_prompts(self):
        rows, had = shell.without_prompts(["user@box:~$ nmap <RHOST>", "Nmap done"], "shellsession")
        self.assertEqual((rows, had), (["nmap <RHOST>", ""], True))
        rows, had = shell.without_prompts(["# a comment", "nmap <RHOST>"], "bash")
        self.assertEqual((rows, had), (["# a comment", "nmap <RHOST>"], False))

    def test_values_are_not_options(self):
        self.assertEqual(commands("tool -n -5 '-x' -v")[0].options(), [("-n", "-5"), ("-v", None)])

    def test_it_never_hangs_on_broken_text(self):
        for text in ("'", '"', "$(", "`", "<", "a <<", "a << 'EOF'", "\\", "((((", "a > ", "<#", "'\n\n'"):
            for lang in ("bash", "cmd", "powershell"):
                commands(text, lang)


if __name__ == "__main__":
    unittest.main()
