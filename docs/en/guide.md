# Using Misfire

[Español](../es/guia.md) | [Back to the front page](../../README.md)

## Before you start

You need [Claude Code](https://code.claude.com/docs/en/overview) and Python 3.9 or later. There is nothing else to install.

Keep the material of the course in one folder, with one folder per module that starts with its number:

```text
my-course/
├── material/
│   ├── 01_Shares/
│   │   ├── 01_Listing shares.md      the text of the section and, at the end, your writeup
│   │   ├── 02_Reading files.md
│   │   └── 99_Walkthrough.md         optional
│   ├── 02_Tickets/
│   └── Cheatsheets/
│       └── 01_Shares.md              optional
└── notes.md                          Misfire creates it if it is not there
```

If yours is organised in another way, `setup` lets you change the rules. A module without writeup, walkthrough or cheatsheet works too.

## 1. Install it

From a terminal:

```bash
claude plugin install misfire --marketplace CrimsonZ01/misfire
```

If your version does not know `--marketplace`, it takes two steps:

```bash
claude plugin marketplace add CrimsonZ01/misfire
claude plugin install misfire@misfire
```

In the desktop app the `/plugin` command is not available. Go to **Customize → Plugins → Add → Add marketplace**, choose to add it from a
repository, write `CrimsonZ01/misfire` and install Misfire. Anthropic explains [every step](https://support.claude.com/en/articles/13837440-use-plugins-in-claude).

The commands show up in the sessions you open from then on. To update it from a terminal: `claude plugin update misfire@misfire`.

## 2. Create the notebook

Open Claude Code in the folder of the course and run `/misfire:setup`. It asks for the notes file, the folder with the material, how many
modules there are and the language. Then it shows what it found in the first module, with the line where your writeup starts, so you can correct it.

This is done once. It creates `notes.md` with a legend of placeholders, and `.misfire/` with its settings, backups and records.

## 3. Write a module

```text
/misfire:write 1
```

Claude reads every file of the module and writes notes that work against any target: techniques, prerequisites, complete commands, expected
result, attack chain, noise and clean-up. Lab data stays out, and alternatives go to an annex.

It tells you what was missing in the material, where the sources disagree and which commands nobody has run.

## 4. Audit it

```text
/misfire:audit 1
```

Do it in a new conversation, so that whoever audits does not remember having written it. The program checks, a read-only agent compares the
notes with the material, Claude fixes what they find and the program decides whether the module can be closed.

If it stays open, it says why. An open module with a clear list is a good result. At the end you get a report:

![Findings in the report](../img/findings-en.png)

When you finish the last module, `/misfire:audit all full` goes through all of them.

## If you already have notes

| You have | Use |
|---|---|
| A lab diary, with real addresses, users and flags | `/misfire:clean 1`, module by module |
| `USER`, `USERNAME` and `USR` for the same thing | `/misfire:placeholders`. It shows you the changes and waits for your approval |
| Good notes that you do not want to audit now | Ask to protect them without an audit. The report will say that they were not audited |

## The options of your own tools

Misfire ships the options of 298 tools, most of them collected on Kali 2026.3. Yours may have other versions. To compare with them:

1. Ask Claude for the list of tools in your notes, or run `misfire.py tools --output tools.txt`.
2. Copy `tools.txt` and [collect_help.py](../../plugin/scripts/collect_help.py) to the machine that has the tools and run
   `python3 collect_help.py --tools tools.txt -o help.json`. It only asks each tool for its help.
3. Save `help.json` in `.misfire/help/`. From then on it wins over the shipped one.

For PowerShell modules, use [collect-cmdlets.ps1](../../plugin/scripts/collect-cmdlets.ps1).

## The checker on its own

It is a Python program with no dependencies, and it does not need Claude. From a copy of this repository:

```bash
python plugin/scripts/misfire.py init --document notes.md --modules 12
python plugin/scripts/misfire.py check
python plugin/scripts/misfire.py check --summary
python plugin/scripts/misfire.py report
```

`check` ends with 1 when something has to be fixed, so it also works in CI.
