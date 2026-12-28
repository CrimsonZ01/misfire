"""Renaming placeholders in the whole document at once."""
import json
import pathlib
import unittest

from support import LEGEND, Notes, module
from misfirelib import rename
from misfirelib.ledger import close
from misfirelib.notebook import MisfireError

BODY = "```bash\nnxc smb <AA> -u <BB> -p <AA>\n```\n\nThen `<AA>` again, and <BB> without backticks."


class Rename(unittest.TestCase):
    def changes(self, notes, data):
        path = pathlib.Path(notes.root, "map.json")
        path.write_text(json.dumps(data), encoding="utf-8")
        return rename.load_changes(str(path))

    def run_it(self, notes, data):
        nb = notes.notebook()
        rename.apply(nb, rename.plan(nb, self.changes(notes, data)))
        return notes.read()

    def test_every_appearance_changes_at_once(self):
        with Notes(BODY) as notes:
            text = self.run_it(notes, {"AA": "BB", "<BB>": "<CC>"})     # AA becomes BB and BB becomes CC: AA must not end up as CC
            self.assertIn("nxc smb <BB> -u <CC> -p <BB>", text)
            self.assertIn("Then `<BB>` again, and <CC> without backticks.", text)

    def test_one_name_can_split_in_two(self):
        with Notes(BODY) as notes:
            line = next(n for n, row in enumerate(notes.read().split("\n"), 1) if row.startswith("nxc"))
            text = self.run_it(notes, {"AA": {"RHOST": [line], "TARGET_IP": "rest"}})
            self.assertIn("nxc smb <RHOST> -u <BB> -p <RHOST>", text)
            self.assertIn("Then `<TARGET_IP>` again", text)

    def test_nothing_is_written_if_something_does_not_fit(self):
        cases = [({"NOPE": "USER"}, "not in the notes"), ({"AA": {"RHOST": [1]}}, "is not on line 1"), ({"AA": {"RHOST": []}}, "is also on lines"),
                 ({"AA": "my name"}, "naming rule"), ({"AA": {"X1": "rest", "X2": "rest"}}, "only one name"), ({"AA": 3}, "new name"), ([], "has to be like")]
        with Notes(BODY) as notes:
            before = notes.read()
            for data, reason in cases:
                with self.assertRaises(MisfireError) as error:
                    self.run_it(notes, data)
                self.assertIn(reason, str(error.exception))
            self.assertEqual(notes.read(), before)

    def test_closed_modules_stay_as_they_are(self):
        with Notes(text=LEGEND + module(1, 2, "`<RHOST>`") + module(2, 2, "`<RHOST>`")) as notes:
            close(notes.notebook(), 1, without_audit="old notes")
            with self.assertRaises(MisfireError) as error:
                self.run_it(notes, {"RHOST": "TARGET_IP"})
            self.assertIn("closed modules would change: 1", str(error.exception))

    def test_line_endings_and_bom_survive(self):
        with Notes(BODY) as notes:
            path = pathlib.Path(notes.path)
            path.write_bytes(b"\xef\xbb\xbf" + notes.read().replace("\n", "\r\n").encode("utf-8"))
            before = path.read_bytes()
            nb = notes.notebook()
            rename.apply(nb, rename.plan(nb, self.changes(notes, {"AA": "B1"})))
            self.assertEqual(path.read_bytes(), before.replace(b"<AA>", b"<B1>"))

    def test_only_other_changes_are_shown(self):
        with Notes(BODY) as notes:
            old = notes.notebook().doc
            self.run_it(notes, {"AA": "RHOST"})
            self.assertEqual(rename.differences(old, notes.notebook().doc), ([], []))
            notes.write(notes.read().replace("again", "twice"))
            self.assertEqual(len(rename.differences(old, notes.notebook().doc)[0]), 2)

    def test_both_counts_agree(self):
        with Notes(BODY) as notes:
            doc = notes.notebook().doc
            names = {name for _, _, name, _ in rename.appearances(doc)}
            self.assertEqual(sum(rename.second_count(doc, names).values()), len(rename.appearances(doc)))

    def test_the_legend_says_where_each_name_goes(self):
        text = "# Course\n\n" + module(1, 2, "`<USER>` `<OWN>`") + module(2, 2, "`<USER>`")
        with Notes(text=text) as notes:
            tables, unknown = rename.legend_rows(notes.notebook().doc, "en")
            self.assertEqual((sorted(tables), unknown), ([0, 1], ["OWN"]))
            self.assertIn("u.example", tables[0][0])


if __name__ == "__main__":
    unittest.main()
