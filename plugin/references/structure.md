# Default structure

Used when the notebook has no structure guide of its own (`.misfire/<notebook>/style.md`).
Headings are written in the language of the notes. The line starting with `> Module` is how the checker finds
each module, so keep it exactly: `> Module 3/12 — Course` in English, `> Módulo 3/12 — Curso` in Spanish.

````markdown
---

## Title of the module

> Module 3/12 — Name of the course
> Main tools: **tool A**, **tool B**
> Placeholders: the common ones are in the general legend. The table below defines the ones used only here.

| Placeholder | What it is | Format | Made-up example | Do not confuse with |
|---|---|---|---|---|
| `<ONLY_HERE>` | ... | ... | `example` | — |

Two or three lines: what the module covers and when it is useful.

### 1. Name of the technique

What it does and why it works.

**Prerequisites:** ...

**Attack chain:** what makes it possible → this technique → what it opens.

#### Main path

```bash
tool --option <PLACEHOLDER>
```

What the important options do.

**Expected result:** what you see when it works, in general terms.

**OpSec:** how noisy it is and what it leaves behind.

**Clean-up:** how to put things back.

#### Annex A — Same result with another tool

Equivalent to the main path. Its own steps, expected result and clean-up.

#### Commands

| Command | What for |
|---|---|
| `tool --option <PLACEHOLDER>` | ... |

### 12. The whole chain

The techniques of the module put together, step by step, as they would be used against another target.
````

## Rules

- The legend, once, at the beginning of the file. A placeholder is defined there if several modules use it, or in the
  table of its module if only one does. Never in both.
- Sections follow the order of the module, numbered from 1.
- Checklists (`- [ ]`) for things to verify on site; tables for options, comparisons and command summaries.
- The summary of commands is for sections with several. Under one or two commands it only repeats them.
- No heading level is skipped.
