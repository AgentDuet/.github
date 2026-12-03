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
except ImportError:  # Python before 3.11: use tomli if present, else report nothing
    try:
        import tomli as tomllib  # type: ignore[no-redef]
    except ImportError:
        tomllib = None  # type: ignore[assignment]

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def main() -> None:
    kind = sys.argv[1] if len(sys.argv) > 1 else ""
    if kind not in ("extras", "groups"):
        raise SystemExit("usage: pyproject_deps.py extras|groups")
    if tomllib is None:
        print(f"pyproject_deps.py: no TOML parser on Python {sys.version.split()[0]}; skipping {kind}", file=sys.stderr)
        return
    try:
        with open("pyproject.toml", "rb") as f:
            data = tomllib.load(f)
    except (OSError, ValueError) as e:  # TOMLDecodeError is a ValueError
        print(f"pyproject_deps.py: cannot read pyproject.toml: {e}", file=sys.stderr)
        return
    if kind == "extras":
        project = data.get("project")
        table = project.get("optional-dependencies") if isinstance(project, dict) else None
        sep = ","
    else:
        table = data.get("dependency-groups")
        sep = " "
    names = table if isinstance(table, dict) else {}
    print(sep.join(n for n in names if isinstance(n, str) and NAME.fullmatch(n)))


if __name__ == "__main__":
    main()
