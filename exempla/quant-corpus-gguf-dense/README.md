# Wave C (Part 1) — GGUF Dense + Q8_0 Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for the 4 dense / `Q8_0` GGUF variants of `SmolLM2-1.7B-Instruct` (`f32`, `f16`, `bf16`, `q8_0`), with `0 host syncs` per decode step.

## Usage

```bash
faber run --device metal exempla/quant-corpus-gguf-dense -- \
  /path/to/smollm2-1.7b-f32.gguf [format] [--verify]
```

Pass `--verify` to fail closed if `decoded_eos` does not match the pinned oracle string (`oracle_verify=PASS` on match).

### Opt-in `f16-widened` route

Format `f16-widened` admits an `f16` GGUF by widening the seven per-layer
projection matrices to `f32` on the device at load time (`ds.widen_f16_f32`)
and then running the tuned dense `⇇ ·` projections that `gguf/f32` uses,
instead of the scalar per-row `ds.gemv_f16` reduction. The conversion is exact
for every finite `f16` value. The embedding stays native `f16`
(`ds.gather_wide_f16`), so the cost is roughly 2× the native `f16` projection
memory; the route prints `resident_bytes=<n>` for the widened matrices and
pins the same `decoded_eos` (`' Paris.'`) as `gguf/f16`.

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `tok/s` | Oracle Match |
| --- | ---: | --- |
| `gguf/f32` | `14.04` | Exact (`' Paris.'`) |
| `gguf/f16` | `1.12` | Exact (`' Paris.'`) |
| `gguf/f16-widened` | pending | same oracle as `gguf/f16` |
| `gguf/bf16` | `34.39` | Exact (`' Paris.'`) |
| `gguf/q8_0` | `0.75` | Exact (`' Paris.\nThe capital of France is Paris.\nThe capital of France is Paris...'`) |

`gguf/f32` and `gguf/bf16` lower through tuned dense `⇇ ·` GEMV, whereas `gguf/f16` (`ds.gemv_f16`) and `gguf/q8_0` (`q8_0.linear_matvec`) currently execute 1-thread-per-row scalar `reduce via sum` kernels and are compute/dispatch-bound rather than bandwidth-bound.

4/4 exact oracle matches on `--device metal`.
