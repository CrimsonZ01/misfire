---
name: clean
description: Turn old cybersecurity notes into reusable ones, module by module. It replaces lab addresses, users, passwords, hashes, share and machine names with placeholders, removes flags and exercise answers, turns copied writeups into general procedures, and proves that no technique was lost. Use it when somebody wants to clean, normalise, generalise or sanitise pentest or course notes, or to take lab data out of them before reusing or sharing them.
argument-hint: "[module number]"
allowed-tools: Read, Glob, Grep, Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" status *), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" status *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" sources *), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" sources *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" check *), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" check *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" words *), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" words *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" backup *), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" backup *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" compare *), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" compare *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" coverage *), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" coverage *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" legend *), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py" legend *)
---

# Clean old notes

For notes written as a lab diary: real addresses and users, pasted output, flags. The result keeps every technique and loses
everything that only makes sense in that lab.

`misfire` below means this command (keep the quotes, the path can contain spaces):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/misfire.py"
```

If `python3` is missing or older than 3.9, use `python`. On Windows it usually has to be `python`.

Module asked for: $ARGUMENTS

## 1. Prepare

`misfire status`. One module per run; if none was given, `misfire check --summary` shows which ones still have names from the lab:
propose the first and ask. Confirm it in one line. Notes without modules can be cleaned too: add a line `> Module 1/1 — Title`
under the title so that Misfire knows where they start.

`misfire backup`, and tell the person the name of the copy.

Read `method.md`, `structure.md` and `placeholders.md` in `${CLAUDE_PLUGIN_ROOT}/references/`, the legend, the whole module and, if
the notebook has it, its material (`misfire sources <N>`).

## 2. Find the names before replacing them

`misfire check <N>` finds addresses, hashes, domains and machine names. The rest looks like ordinary words: users, groups, shares,
files, sessions. Run `misfire words <N> --json`, go through the whole list and record what belongs to the lab with `--lab`, and what
is ordinary with `--ok`. Ask about the doubtful ones. That list covers the commands and whatever looks odd in a sentence, not
everything: add with `--lab` the names you see while reading. Replacing before this step leaves names behind.

## 3. Transform the module where it is

1. Every value of the lab becomes a placeholder of the legend, chosen by what it means in that command. Also in headings, notes and
   comments. If the notes have no legend, `misfire legend` prints the rows for the placeholders you have used and says where they go.
2. Questions, hints, flags and answers disappear.
3. Pasted writeups become a general procedure: technique, commands, tools, steps and attack chain stay; the story and the
   literal output go, replaced by the expected result.
4. The structure and the annexes follow the method. If the text links several techniques, write the chain.
5. If the material has something the notes were missing, add it, generalised.

Nothing technical can be lost: no technique, command, tool, relevant option, prerequisite, warning, alternative or step. Do not touch other modules.

## 4. Prove it

1. `misfire compare <N>` lists the commands, options and numeric values that were in the backup and are not in the notes any more.
   Bring back each one, or say why it is gone.
2. It does not compare prose. Read the backup next to the new text, looking for warnings, prerequisites and steps that got lost.
3. `misfire check <N>` with nothing left under names from the lab.
4. Read the module from top to bottom once more, looking only for names. The program finds the ones it was told about.

Other findings of `check` are for the audit. Do not solve them here, and do not accept them.

## 5. Tell the person

What was generalised, what was removed, what was kept, what was added from the material, the output of `compare` and what `check` leaves
for the audit. Then the next module to clean, or `/misfire:audit <N>` for this one: clean notes are not verified notes.
