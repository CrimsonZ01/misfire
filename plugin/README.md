# Misfire

Cybersecurity notes that get checked before you trust them. This plugin turns course material and your own writeups into notes for any target, and compares every command in them
with the options its tool really has. It needs Python 3.9 or later and nothing else.

| Command | What for |
|---|---|
| `/misfire:setup` | Once per course: where your material is, language, preferred tools and a legend of placeholders |
| `/misfire:write 3` | Writes module 3 from the section text, your writeup, the walkthrough and the cheatsheet |
| `/misfire:audit 3` | Checks it, fixes it and closes it only if everything passes |
| `/misfire:clean 3` | Turns an old lab diary into notes for any target |
| `/misfire:placeholders` | Gives one name to each thing, in the whole document at once |

It never runs the commands of your notes and it does not use the network. A hook runs before each edit of a Markdown file and stops the ones that would change a module you already closed.

Guide, results and limits: https://github.com/CrimsonZ01/misfire
