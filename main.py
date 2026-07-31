"""Backward-compatible entry point. Prefer `puppy-data` or `python -m puppy_data`."""

from puppy_data.cli import main

raise SystemExit(main())
