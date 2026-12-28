#!/bin/sh
# Runs before every edit. It only looks at Markdown files and at Misfire's own records,
# and it never stops anything because of a problem of its own: no Python, no guard.
event=$(cat)
case "$event" in
  *.md\"*|*.markdown\"*|*state.json\"*|*accepted.json\"*) ;;
  *) exit 0 ;;
esac
here=$(dirname "$0")
for python in python3 python py; do                         # on Windows, python3 is often an empty shortcut
  if "$python" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
    printf '%s' "$event" | "$python" "$here/../scripts/misfire.py" guard
    exit 0
  fi
done
exit 0
