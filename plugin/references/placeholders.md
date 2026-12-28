# Placeholders

Whoever uses the notes has to know what to write in each placeholder, and the command has to work once it is filled in.

- One idea, one name, in the whole document.
- One name, one meaning and one format.
- Every name is defined in a legend: the general one, or the table of the only module that uses it.

## Names

- Capitals, digits and underscores: `<DC_IP>`. No spaces, accents or lowercase.
- Fixed endings say the format: `_IP`, `_FQDN`, `_DN`, `_SID`, `_HASH`, `_PASS`, `_PORT`. Without ending, a short name, except the
  classics everybody reads the same way: `<RHOST>` and `<LHOST>` are addresses.
- Roles: `TARGET_` is the goal, `VICTIM_` the one in between, `PARENT_` and `CHILD_` the domains, `NEW_` what the attacker creates.
- The account that runs the command and the account it acts on never share a name: `<USER>` and `<TARGET_USER>`. When an account acts
  on itself, as in `sudo usermod -aG <GROUP> <USER>`, there is only one: `<USER>`.
- Extensions go outside when the value is a name (`<SCRIPT>.ps1`) and inside when it is a specific file (`<PFX>`).
- What is fixed goes outside: the `$` of computer accounts, the `:` before a hash, `DC=` never before something that already has it.

## Legend

One table per topic: placeholder, what it is, format, made-up example, do not confuse with.
The examples are invented, belong together (same domain, same machines) and use reserved values: domains ending in
`.example`, and addresses from 192.0.2.0/24, 198.51.100.0/24 and 203.0.113.0/24.

## Deciding

- Decide by what it means in each command, never because two names look alike or one is more frequent.
- Look at the tool and the option: `--host` wants an address, Kerberos wants a full name, `-u` wants an account.
- Few placeholders is not the goal. No synonyms and no ambiguity is.
- Shell variables (`$user`) are not placeholders. Leave them.
