#!/usr/bin/env bash
# Fresh-process diagnostic proof for EXL3 undersized geometry guards.
#
# Undersized inputs would also trap on out-of-bounds reads if a guard were
# removed, so bare expect_failure cannot isolate the guard. Running each
# undersized case in its own process and checking the exact panic diagnostic
# proves the guard itself rejected the geometry before the kernel body ran.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PKG="$ROOT/tests/exl3-geometry-guards"
WORKSPACE="${LIBRARY_HOME:-$(cd "$ROOT/.." && pwd)}"

fail() {
    echo "exl3-geometry-guards: FAIL: $1" >&2
    exit 1
}

resolve_faber() {
    local candidate
    if [[ -n "${FABER_BIN:-}" ]]; then
        printf '%s\n' "$FABER_BIN"
        return 0
    fi
    for candidate in \
        "$WORKSPACE/radix/target/debug/faber" \
        "$WORKSPACE/radix/target/release/faber" \
        "$WORKSPACE/faber/target/debug/faber" \
        "$WORKSPACE/faber/target/release/faber"
    do
        if [[ -x "$candidate" ]]; then
            printf '%s\n' "$candidate"
            return 0
        fi
    done
    if command -v faber >/dev/null 2>&1; then
        command -v faber
        return 0
    fi
    if [[ -n "${HOME:-}" && -x "$HOME/.faber/bin/faber" ]]; then
        printf '%s\n' "$HOME/.faber/bin/faber"
        return 0
    fi
    echo "exl3-geometry-guards: no faber binary found; set FABER_BIN" >&2
    exit 1
}

FABER="$(resolve_faber)"

# Keep default local runs independent of the checkout's directory name by
# linking this checkout as gradus inside a temporary library home.
STUB_HOME=""
cleanup() {
    if [[ -n "$STUB_HOME" && -d "$STUB_HOME" ]]; then
        rm -rf "$STUB_HOME"
    fi
}
trap cleanup EXIT

if [[ -n "${LIBRARY_HOME:-}" ]]; then
    RESOLVED_HOME="$LIBRARY_HOME"
else
    STUB_HOME="$(mktemp -d)"
    ln -s "$ROOT" "$STUB_HOME/gradus"
    RESOLVED_HOME="$STUB_HOME"
fi

check_case() {
    local mode="$1"
    local expected="$2"
    local out rc
    set +e
    out="$("$FABER" run --library-home "$RESOLVED_HOME" "$PKG" -- "$mode" 2>&1)"
    rc=$?
    set -e
    if [[ "$rc" -eq 0 ]]; then
        fail "$mode completed cleanly; expected panic containing '$expected'"
    fi
    if [[ "$out" != *"$expected"* ]]; then
        fail "$mode exited $rc without '$expected'; got: $out"
    fi
}

check_case "reconstruct-tk" "reconstruct_bits: invalid args"
check_case "reconstruct-tn" "reconstruct_bits: invalid args"
check_case "reconstruct-width" "reconstruct_bits: invalid args"
check_case "owned-slab-combine-undersized" "owned_slab_combine: invalid slab geometry"

echo "exl3-geometry-guards: ok (4 undersized geometry diagnostics verified)"
