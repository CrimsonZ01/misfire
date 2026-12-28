# Changelog

## 1.0.1

- It recognises options that a tool still accepts and that no longer do anything, and says what to use instead. They are the ones of NetExec: `--smb-sessions`, `--groups`, `--computers`,
  `--filter-shares` and `--loggedon-users-filter` in `nxc smb`, and `--trusted-for-delegation` in `nxc ldap` from its version 1.6. Version 1.0.0 took them as good, and its README recommended the first one.
- It never proposes one of them as the fix of another.
- The results are corrected: what was wrong, and that the clean-up with `remove object` had one argument too many and only gave an error. The installation is explained for the terminal and for the desktop app.

## 1.0.0

First public version.

- Five commands: `setup`, `write`, `audit`, `clean` and `placeholders`, in English and Spanish.
- A checker with the options of 298 tools and 757 PowerShell commands.
- A reviewer that can only read, eight gates to close a module and a hook that protects the closed ones.
- A report in a single file that works offline.
