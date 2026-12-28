#!/usr/bin/env python3
"""Misfire: check cybersecurity notes before you trust them. Python 3.9 or later, no dependencies."""
import os
import sys

if sys.version_info < (3, 9):
    sys.exit("misfire: it needs Python 3.9 or later")
sys.dont_write_bytecode = True                              # the plugin folder stays as it was installed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from misfirelib.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
