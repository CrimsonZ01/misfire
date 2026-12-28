---
name: setup
description: Create a Misfire notebook, or change one, before writing or auditing cybersecurity notes. Use it the first time somebody wants to turn a course, certification path or training material into notes with Misfire, when another Misfire command says there is no notebook, or to change paths, language, preferred tools or the structure the notes follow.
argument-hint: "[notes file] [folder with the material]"
allowed-tools: Read, Glob, Grep, Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" status *), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" status *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" sources *), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" sources *)
---

# Set up a notebook

A notebook is one Markdown file with the notes of a whole course, plus the folder `.misfire/<name>/` where Misfire keeps
its settings, backups and records. This is asked once. After that, every other command already knows the paths.

`misfire` below means this command (keep the quotes, the path can contain spaces):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py"
```

If `python3` is missing or older than 3.9, use `python`. On Windows it usually has to be `python`.

What the person wrote: $ARGUMENTS

## 1. See what is there

Run `misfire status`. If there is already a notebook, show it and ask what to change. Settings are edited in
`.misfire/<name>/config.json`.

## 2. Ask only what you cannot find out

Look first: the notes file and the material folder are often in the arguments or in the current folder. Then ask, in one go:

1. **Notes file.** It may exist or not. If it does not, it is created with a legend.
2. **Folder with the material**: one folder per module, starting with its number (`07_Kerberos Attacks`).
3. **How many modules** the course has, and the **language** of the notes.
4. **A document whose structure they like**, if they have one. It is optional.

## 3. Create it

```
misfire init --document "<file>" --source "<folder>" --modules <N> --language <en|es> --course "<title>"
```

If the notes already exist, their line endings and BOM are detected and respected.

## 4. Check that the material is understood

Run `misfire sources 1`, or the first module that has material. Tell the person, in a short table, what was found: sections,
which ones have a writeup and in which line it starts, walkthrough, cheatsheet. They know their files, so let them correct it.

| Problem | Setting in config.json, under `source` |
|---|---|
| The folder of a module is not found | `module`, for example `"Week {n:02d}*"` |
| A writeup is not detected, or starts in the wrong place | `writeup`, an expression that matches its first heading |
| The walkthrough is another file | `walkthrough`, for example `"99_*.md"` |
| Files that are not material | `ignore`, a list of patterns |

Not having a writeup, walkthrough or cheatsheet is fine. Misfire works with what there is.

## 5. The structure guide

If they gave you a document to follow, read its table of headings and two or three complete sections, not the whole file.
Write `.misfire/<name>/style.md`, 80 lines at most: hierarchy of headings, how a technique is introduced, how commands,
results, alternatives and clean-up are presented, tables and checklists, level of detail.

Only the shape. No commands and no names from that document: they may be wrong or belong to a lab, and copying the example is
how those mistakes spread. Show the guide and adjust it with them.

If there is no such document, `${CLAUDE_PLUGIN_ROOT}/references/structure.md` is used. No need to copy it.

## 6. Preferred tools

`prefer` in config.json says which tool is the main path and which goes to an annex. The defaults are `nxc` before
`crackmapexec` and `ligolo-ng` before `chisel`. Ask if they want others.

## 7. The options of their own tools

Misfire ships the options of more than 280 tools and 750 PowerShell commands, most of them collected on Kali. If the person uses others,
or other versions:

1. `misfire tools --output tools.txt` lists the ones in the notes.
2. They copy that file and `${CLAUDE_PLUGIN_ROOT}/scripts/collect_help.py` to the machine that has the tools and run
   `python3 collect_help.py --tools tools.txt -o help.json`. It only runs `--help`.
3. They save the result in `.misfire/help/`. For PowerShell modules there is `collect-cmdlets.ps1`.

It is optional. Without it, commands of unknown tools show up as unverified.

## 8. If there were notes already

Offer the two ways and let them choose, module by module if they want:

- Audit them with `/misfire:audit`.
- Protect them as they are: `misfire close <N> --without-audit "<reason>"`. Nobody can change them by accident, and every
  report says that they were not audited.

Finish with `misfire status` and the next command to run.
