#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export BIOWEB_PROJECTS_ROOT="$(mktemp -d)"
name="bioresearch-test-$$"
test_compose() { docker compose -p "$name" "$@"; }
cleanup() {
  test_compose down -v
  python3 -c 'import shutil,os;shutil.rmtree(os.environ["BIOWEB_PROJECTS_ROOT"])'
}
trap cleanup EXIT
test_compose build api
test_compose run --rm --user "$(id -u):$(id -g)" -e BIOWEB_TEST=1 -v "$PWD/../docs/reviewer_start_here.md:/test-repo/docs/reviewer_start_here.md:ro" api python -m unittest discover -v tests
