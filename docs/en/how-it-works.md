# How it works

[Español](../es/como-funciona.md) | [Back to the front page](../../README.md)

When you ask a language model to audit the notes it wrote, it reads them again and says they are fine. Misfire splits the audit between three
parties that cannot cover for each other.

| Who | What it does | What it cannot do |
|---|---|---|
| **A program** | Compares every command with the real options of its tool, looks for lab names and undefined placeholders, and closes modules | Understand whether an explanation is true |
| **A reviewer agent** | Reads the notes next to the material and reports what is missing, wrong or dangerous | Edit anything. Its only tools are read and search |
| **You** | Approve exceptions and any change to a closed module | |

Claude writes and fixes, but it does not decide when a module is finished.

## What the program checks

| Group | Examples |
|---|---|
| Commands | An option, subcommand, module or argument that does not exist. An option an old version had, ignored now without a word, or still accepted and doing nothing. A clean-up that deletes the whole object |
| Evidence | A command nobody has run and no help backs, presented as if it were sure |
| Placeholders | Used and not defined, defined twice, or wrong once filled in: `DC=<DOMAIN_DN>` becomes `DC=DC=north` |
| Lab names | Addresses, hashes, domains, flags, and any name you or Claude marked as belonging to the lab, also inside `<...>` |
| Format | Unclosed code blocks, long dashes instead of hyphens, invisible characters, broken tables |
| Coverage | A file of the material, or a part of it, that did not end up anywhere |
| Closed modules | A closed module whose text has changed |

It understands Bash, cmd and PowerShell well enough to know which word is an option of which tool, through pipes, `sudo`, `proxychains`,
nested commands and variables. It never runs anything.

### Where the options come from

- **Kali 2026.3**: the help screens of 266 tools and Linux commands, and the manual pages of the ones whose help is a summary.
- **Source code**: 20 tools that are not installed there, such as bloodyAD or Rubeus, the functions of PowerView and Powermad, and whatever the latest NetExec and
  Impacket have added since. An option is a mistake only if it is in neither version.
- **Windows PowerShell 5.1**: the parameters of its own commands.

A Linux command is only included if every example that tldr-pages has for it passes without a complaint. The rest are counted apart as "not checked".
Everything is in [plugin/scripts/misfirelib/data](../../plugin/scripts/misfirelib/data), with versions and dates.

### Names that look like any other word

Looking for lab names with patterns is not enough, because a share called `HarvestPlans` looks like any other word. Misfire works like a spell checker:
it lists every word it does not know, once, and somebody decides whether it is ordinary or belongs to the lab. From then on it looks for the
lab ones everywhere.

## What backs each command

| Mark in the report | Meaning |
|---|---|
| Run | Your writeup shows it with its real output |
| Help | Its options match the help of the tool |
| Documentation | Somebody checked it against an official page, and the page is written down |
| Unverified | None of the above, and the notes say so |
| Nothing | None of the above, and the notes do not say so. This has to be solved before closing |

## Closing a module

`close` goes through eight gates: format, placeholders, lab names, commands, evidence, coverage, review, and that no other closed module has changed.
If one fails, the module stays open and it says which one.

![Table of the report: one row per module and one column per gate](../img/gates-en.png)

When it closes, the program stores a fingerprint of the text. From then on a hook runs before every edit Claude makes, and stops the ones
that would change a closed module. Reopening it needs your permission and leaves a record with the reason. Edits you make yourself in
another program are not stopped, but the next check notices them.

## What there is in `.misfire/`

```text
.misfire/
├── .gitignore               nothing in this folder goes to git
└── course/
    ├── config.json          paths, language, format and preferred tools
    ├── words.json           ordinary words and names from the lab
    ├── coverage/01.csv      where each part of the material ended up
    ├── review/01.json       what the reviewer said, and what was done about it
    ├── evidence.json        commands checked against documentation
    ├── accepted.json        findings kept on purpose, with the reason
    ├── state.json           closed modules, with their fingerprints and history
    ├── backups/
    └── report.html
```

Obsidian ignores folders that start with a dot, so none of this shows up in your searches or in the graph.

### Settings worth knowing

| In `config.json` | What for |
|---|---|
| `source.module` | How the folder of a module is called, for example `"Week {n:02d}*"` |
| `source.writeup` | How your writeups start, if they are not detected |
| `prefer` | The main tool and the ones it replaces, which can only appear in an annex |
| `format.one_line_commands` | Keep every command on a single line |
| `annex` | Words that mark a heading as an annex |
