#!/bin/sh
# Unregistered calibration probe (exploration): what lintrunner's exit status does for five adapter outcomes.
# Run in an empty git repo holding one .py file and lintprobe_adapter.py (copied as adapter.py).
set -u
for mode in error advice silent crash garbage; do
  printf "[[linter]]\ncode = 'PROBE'\ninclude_patterns = ['**/*.py']\ncommand = ['python3', 'adapter.py', '%s']\n" "$mode" > .lintrunner.toml
  lintrunner --all-files --force-color >/dev/null 2>&1; echo "$mode -> lintrunner exit $?"
done
