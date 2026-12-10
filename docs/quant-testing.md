# Quant testing tiers & timeout discipline

Quantization and model-state work spans fast unit kernels (seconds) to
full-model conversion (GBs, minutes). Running everything at full scale on every
edit is slow and can swap/OOM the dev machine, so tests are tiered by size and
governed by strict timeouts.

## Non-negotiable timeout limits

- **Individual test:** `< 60s` (`--test-timeout 45` by default in `scripta/test` and `scripta/check-tests-spot`).
- **Test suite / verification pass:** `< 180s` (`--suite-timeout 165` by default in `scripta/test`, `scripta/check-tests-spot`, and `scripta/check-compile`).
- If a test cannot finish comfortably inside these limits without swapping, refactor the test (smaller dev-smoke shapes, sampled rows/oracles, or consolidating per-file JIT startup overhead) rather than raising timeouts.

## Watch out: `faber test src/foo.fab` runs the whole package

Inside a package (where `faber.toml` exists), `faber test src/foo.fab` resolves
the package root and runs **all 1,600+ tests** silently until completion. Always
use `./scripta/test` for file-scoped, directory-scoped, or filtered runs — it
resolves exact test titles via `faber test --list`, runs in live-progress
batches, and kills the entire process group on timeout.

## Tiers

| Tier | What | Budget | When |
| :--- | :--- | :--- | :--- |
| Dev smoke | Small shapes, oracle checks (brute-force, f64 reference, sampled rows), boundary codes (`./scripta/test <file> [filter]`) | `< 45s` / test, `< 165s` / pass | Every edit |
| Spot CI | `./scripta/check-tests-spot`: core filters + up to 2 tests per changed `src/**/*.fab` file | `~30-60s` (hard cap `165s`) | Every PR |
| Nightly package | `faber test --test-timeout 45 .` over the whole `src/**/*.fab` dev-smoke suite + blocked-count ratchet in CI | Scheduled CI (`timeout-minutes: 15`) | Schedule / manual dispatch |
| Full-scale model parity | Real-checkpoint conversion & full-dimension inference (`exempla/quant-corpus-runner`, `exempla/quantize-safetensors`, streaming & shard-bounded) | Manual / hardware-gated | Explicit verification runs |

Full-model-dimension parity and real-checkpoint conversion live exclusively in
the manually run `exempla/quant-corpus-runner` and `exempla/quantize-safetensors`
drivers (streaming, shard-bounded) — **not** in `faber test .` or the nightly
package test tier. Co-located `src/**/*.fab` tests stay at dev-smoke scale:
sampled-row oracles and small dimensions instead of whole-matrix materialization.

## Commands

```bash
# File-scoped or filtered dev loop (parallel by default, <60s/test, <180s/suite):
./scripta/test src/quant/quantize.fab "UE8M0"
./scripta/test src/model/dequant.fab
./scripta/test --changed

# Override parallelism or CPU-device threads in either direction:
./scripta/test -j 1 src/model/dequant.fab            # force strict serial
./scripta/test -j 6 --threads 2 src/quant/exl3.fab   # scale workers up

# The PR gate set (all bounded <60s/step, <180s/suite; check-compile also accepts -j N):
./scripta/check-source
./scripta/check-compile
./scripta/check-tests-spot

# Whole-package run (CI nightly equivalent; always pass --test-timeout <60s):
"$FABER_BIN" test --test-timeout 45 .
```

Both `scripta/test` and `scripta/check-compile` default to bounded parallelism
(`--jobs = min(4, max(1, cpus // 4))`, overridable via `-j N` / `--jobs N` or
`GRADUS_TEST_JOBS` / `COMPILE_JOBS` in either direction). When running multiple
`scripta/test` workers concurrently, `--threads` auto-scales to
`max(1, cpus // (2 * jobs))` unless overridden with `--threads N`.

`scripta/test` and `scripta/check-tests-spot` report any test over 10s by name.
A test that shows up in that slow report should be shrunk (smaller shapes,
sampled rows, or fewer redundant JIT restarts) — not left to slow every session
down.

## Memory guidance

- Prefer sampled-row/sampled-tile verification over materializing full
  reconstructed matrices; compare against f64 host oracles row by row.
- Do not rebuild/re-parse multi-megabyte fixtures (e.g. full 248k-token GGUF
  tables) inside negative-case error tests; use a tiny same-schema fixture.
- Keep simultaneously live slabs small in tests. A 49152×2048 K=4 slab is
  50 MB on its own; several retained at once, plus whole-package test
  runs, is how dev machines end up swapping.
- Conversion exempla stream by shard/strip by design; if one stops doing
  so, that is a bug, not a sizing knob.
