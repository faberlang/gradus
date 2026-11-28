# Wave C (Part 1) — GGUF Dense + Q8_0 Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for the 4 dense / `Q8_0` GGUF variants of `SmolLM2-1.7B-Instruct` (`f32`, `f16`, `bf16`, `q8_0`), with `0 host syncs` per decode step.

## Usage

```bash
faber run --device metal exempla/quant-corpus-gguf-dense -- \
  /path/to/smollm2-1.7b-f32.gguf [format]
```

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `tok/s` | Oracle Match |
| --- | ---: | --- |
| `gguf/f32` | `14.04` | Exact (`' Paris.'`) |
| `gguf/f16` | `1.12` | Exact (`' Paris.'`) |
| `gguf/bf16` | `34.39` | Exact (`' Paris.'`) |
| `gguf/q8_0` | `0.75` | Exact (`' Paris.\nThe capital of France is Paris.\nThe capital of France is Paris...'`) |

4/4 exact oracle matches on `--device metal`.
