#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")/.."

logs=$(mktemp -d)
names=()
pids=()
failed=()
trap 'kill $(jobs -p) 2>/dev/null; rm -rf "$logs"' EXIT
trap 'exit 130' INT TERM

part() {
  "${@:2}" >"$logs/$1" 2>&1 </dev/null &
  names+=("$1")
  pids+=("$!")
}

finish_parts() {
  for index in "${!names[@]}"; do
    if wait "${pids[$index]}"; then
      echo "ok      ${names[$index]}"
    else
      echo "FAILED  ${names[$index]}"
      failed+=("${names[$index]}")
    fi
  done
  names=()
  pids=()
  if [ "${#failed[@]}" -gt 0 ]; then
    for name in "${failed[@]}"; do
      printf '\n----- %s -----\n' "$name"
      cat "$logs/$name"
    done
    printf '\nFailed: %s\n' "$(IFS=, && echo "${failed[*]}" | sed 's/,/, /g')"
    exit 1
  fi
}

part "install Python packages" uv sync --locked --all-packages
part "install TypeScript packages" pnpm install --frozen-lockfile
part "build kernel" cargo build --locked
finish_parts

part "Rust format" cargo fmt --all --check
part "Rust lint" env CARGO_BUILD_WARNINGS=deny cargo clippy --workspace --all-targets --locked
part "Rust dependencies" cargo deny --locked check -D warnings
part "Rust tests" cargo nextest run --workspace --locked
part "Python format" uv run --no-sync ruff format --check
part "Python lint" uv run --no-sync ruff check
part "Python types" pnpm exec pyright --warnings
part "Python imports" uv run --no-sync scripts/check_imports.py
part "Python tests" uv run --no-sync pytest -n auto
part "TypeScript format and lint" pnpm exec biome ci --colors=off --error-on-warnings
part "TypeScript types" pnpm exec tsc
part "TypeScript tests" pnpm exec vitest run
finish_parts

echo "All checks passed"
