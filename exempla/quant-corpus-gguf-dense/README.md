# Wave C (Part 1) — GGUF Dense + Q8_0 Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for the 4 dense / `Q8_0` GGUF variants of `SmolLM2-1.7B-Instruct` (`f32`, `f16`, `bf16`, `q8_0`), with `0 host syncs` per decode step.

## Usage

```bash
faber run --device metal exempla/quant-corpus-gguf-dense -- \
  /path/to/smollm2-1.7b-f32.gguf [format] [--verify]
```

Pass `--verify` to fail closed if `decoded_eos` does not match the pinned oracle string (`oracle_verify=PASS` on match).

For an F16 model, opt in with `f16-widened` as the positional format to widen the seven projection matrices per layer at admission and use tiled F32 projections. These matrices occupy twice their native F16 resident bytes; the embedding remains F16. `resident_bytes` reports projection bytes only, not total model or peak memory. Metal performance and oracle parity for this route remain to be measured.

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `tok/s` | Oracle Match |
| --- | ---: | --- |
| `gguf/f32` | `14.04` | Exact (`' Paris.'`) |
| `gguf/f16` | `1.12` | Exact (`' Paris.'`) |
| `gguf/bf16` | `34.39` | Exact (`' Paris.'`) |
| `gguf/q8_0` | `0.75` | Exact (`' Paris.\nThe capital of France is Paris.\nThe capital of France is Paris...'`) |

`gguf/f32` and `gguf/bf16` lower through tuned dense `⇇ ·` GEMV, whereas `gguf/f16` (`ds.gemv_f16`) and `gguf/q8_0` (`q8_0.linear_matvec`) currently execute 1-thread-per-row scalar `reduce via sum` kernels and are compute/dispatch-bound rather than bandwidth-bound.

4/4 exact oracle matches on `--device metal`.
