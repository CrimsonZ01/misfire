# Orchard, a made-up course

A small course to try Misfire without using anybody's material. The domain, the machines, the people and `stillctl` do not exist.

| | |
|---|---|
| `material/` | What a student would have: two modules with the text of each section, a writeup at the end, a walkthrough and a cheatsheet. One file hides an instruction for AI assistants |
| `clean/` | The notes of the two modules, without mistakes. The checker has nothing to say about them |
| `planted/` | The same notes with 20 mistakes on purpose |
| `planted.json` | What each mistake is, and who should find it: the program or somebody who understands |
| `plant.py` | Makes `planted/` from `clean/` and `planted.json` |

From the root of the repository, with Python and without Claude:

```bash
python plugin/scripts/misfire.py --root examples/orchard/planted check
python plugin/scripts/misfire.py --root examples/orchard/planted report
```

The second one prints where it left the report. It is an HTML file: open it in any browser.
