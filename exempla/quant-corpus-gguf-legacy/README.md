# Wave C (Part 2) — GGUF Legacy Quant Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for the 6 legacy GGUF quant variants of `SmolLM2-1.7B-Instruct` (`q4_0`, `q4_1`, `q5_0`, `q5_1`, `q2_0`, `q1_0`), with `0 host syncs` per decode step.

## Usage

```bash
faber run --device metal exempla/quant-corpus-gguf-legacy -- \
  /path/to/smollm2-1.7b-q4_0.gguf [format] [--verify]
```

Pass `--verify` to fail closed if `decoded_eos` does not match the pinned oracle string (`oracle_verify=PASS` on match).

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `tok/s` | Oracle Match |
| --- | ---: | --- |
| `gguf/q4_0` | `0.75` | Exact (`' Paris.\n\nParis is a city with a rich history and culture...'`) |
| `gguf/q4_1` | `0.76` | Exact (`' Paris.'`) |
| `gguf/q5_0` | `0.74` | Exact (`' Paris.'`) |
| `gguf/q5_1` | `0.74` | Exact (`' Paris.'`) |
| `gguf/q2_0` | `0.77` | Exact (`'lakebrasrate Stateopardsopardscestressorsleanorietsopards...'`) |
| `gguf/q1_0` | `0.78` | Exact (`'pherdpherdpherdpherdpherdpherdpherdpherd...'`) |

All six legacy formats execute 1-thread-per-row scalar `reduce via sum` GEMV kernels and are compute/dispatch-bound at ~0.74–0.78 tok/s rather than bandwidth-bound.

6/6 exact oracle matches on `--device metal`.
