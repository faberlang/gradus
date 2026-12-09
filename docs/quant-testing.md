# Quant testing tiers

Quantization work spans unit kernels (seconds) to full-model conversion
(GBs, minutes). Running everything at full scale on every edit is slow and
can swap/OOM the dev machine, so tests are tiered by size. Pick the tier
that answers your question; do not default to the largest.

## Tiers

| Tier | What | Budget | When |
| :--- | :--- | :--- | :--- |
| Dev smoke | Small shapes, oracle checks (brute-force, f64 reference, sampled rows), boundary codes | seconds per test | Every edit |
| Spot CI | `scripta/check-tests-spot`: core filters + up to 2 tests per changed `src/**/*.fab` file | ~1 min | Every PR |
| Nightly full | `faber test .` over the whole package, blocked-count ratchet in CI | minutes | Schedule / manual dispatch |

Full-model-dimension parity and real-checkpoint conversion live in the
nightly tier and in the `exempla/quant-corpus-runner` /
`exempla/quantize-safetensors` drivers (streaming, shard-bounded), never in
the per-change loop. Co-located `src/**/*.fab` tests stay at dev-smoke
scale: sampled-row oracles instead of whole-matrix comparisons.

## Commands

```bash
# Targeted test by name (the dev loop):
$FABER_BIN test src/quant/quantize.fab "UE8M0"

# The PR gate set:
./scripta/check-source
./scripta/check-compile
./scripta/check-tests-spot

# Nightly-equivalent full run (expect minutes; only when you mean it):
$FABER_BIN test .
```

`check-tests-spot` skips full-model-dimension parity titles when selecting
changed-file tests and reports any spot test over 10s by name. A test that
shows up in that slow report should be shrunk (smaller shapes, sampled
rows) or moved to the nightly tier — not left to slow every session down.

## Memory guidance

- Prefer sampled-row/sampled-tile verification over materializing full
  reconstructed matrices; compare against f64 host oracles row by row.
- Keep simultaneously live slabs small in tests. A 49152×2048 K=4 slab is
  50 MB on its own; several retained at once, plus whole-package test
  runs, is how dev machines end up swapping.
- Conversion exempla stream by shard/strip by design; if one stops doing
  so, that is a bug, not a sizing knob.
