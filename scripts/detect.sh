#!/usr/bin/env bash
# Detects the project type at the repository root and writes it to $GITHUB_OUTPUT:
#   go=true|false   python=uv|pip|files|none   py_tests=true|false   node=true|false
#   py_extras=a,b   py_groups=dev test   (from pyproject.toml)
set -euo pipefail

go=false
if [ -f go.mod ]; then go=true; fi

python=none
if [ -f uv.lock ]; then
  python=uv
elif [ -f pyproject.toml ] || [ -f setup.py ] || [ -f requirements.txt ]; then
  python=pip
elif git ls-files '*.py' | grep -q .; then
  python=files
fi

py_tests=false
if git ls-files | grep -Eq '(^|/)(tests?/.*\.py|test_[^/]*\.py|[^/]*_test\.py)$'; then py_tests=true; fi

node=false
if [ -f package.json ]; then node=true; fi

# Optional extras and dependency groups, installed by the pip path like `uv sync --all-extras`.
py_extras=""
py_groups=""
if [ -f pyproject.toml ]; then
  here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  py_extras="$(python3 -I "$here/pyproject_deps.py" extras)"
  py_groups="$(python3 -I "$here/pyproject_deps.py" groups)"
fi

{
  echo "go=$go"
  echo "python=$python"
  echo "py_tests=$py_tests"
  echo "node=$node"
  echo "py_extras=$py_extras"
  echo "py_groups=$py_groups"
} | tee -a "${GITHUB_OUTPUT:-/dev/null}"
