#!/usr/bin/env python3
"""Print a pyproject.toml's optional extras (comma-separated) or dependency groups (space-separated).

  pyproject_deps.py extras   ->  gemini,grok,all
  pyproject_deps.py groups   ->  dev test

Names come from the repository under test, so only plain names are printed: anything else could
inject extra lines into $GITHUB_OUTPUT or options into pip.
"""

from __future__ import annotations

import re
import sys

try:
    import tomllib
except ImportError:  # Python before 3.11
    import tomli as tomllib  # type: ignore[no-redef]

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def main() -> None:
    kind = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        with open("pyproject.toml", "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return
    if kind == "extras":
        names, sep = data.get("project", {}).get("optional-dependencies", {}), ","
    elif kind == "groups":
        names, sep = data.get("dependency-groups", {}), " "
    else:
        raise SystemExit("usage: pyproject_deps.py extras|groups")
    print(sep.join(n for n in names if NAME.fullmatch(n)))


if __name__ == "__main__":
    main()
