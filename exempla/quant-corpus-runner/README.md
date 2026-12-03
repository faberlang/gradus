# Wave A — Safetensors / MLX Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for the 8 Wave A Safetensors / MLX formats of `SmolLM2-1.7B-Instruct` (`f32`, `f16`, `bf16`, `affine-8bit`, `affine-6bit`, `affine-4bit`, `mxfp8`, `nvfp4`), with `0 host syncs` per decode step and fail-closed `--verify` against pinned `oracles.json` token sequences.

## Usage

```bash
faber run --device metal exempla/quant-corpus-runner -- \
  /path/to/SmolLM2-1.7B-Instruct/base-bf16 [--tokenizer-dir /path/to/base-bf16] [--format <fmt>] [--verify]
```

### Opt-in `f16-widened` route

`--format f16-widened` admits an `mlx/f16` checkpoint by widening the seven
per-layer projection matrices to `f32` on the device at load time
(`ds.widen_f16_f32`) and then running the tiled `f32` projections (`ds.gemv`)
that `f32` uses, instead of the scalar per-row `ds.gemv_f16` reduction. The
conversion is exact for every finite `f16` value. The embedding stays native
`f16` (`ds.gather_wide_f16`), so the cost is roughly 2× the native `f16`
projection memory; the route prints `resident_bytes=<n>` for the widened
matrices and pins the same 32 `gen_ids` as `mlx/f16`.

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `first_top1` | `first_logit` | `gen_ids[0..8]` |
| --- | ---: | ---: | --- |
| `base-bf16` | `7042` | `19.1250` | `[7042, 30, 2, 198, 2, 1, 9690, 198, ...]` |
| `mlx/f16` | `7042` | `19.1250` | `[7042, 30, 2, 198, 2, 1, 9690, 198, ...]` |
| `mlx/f16-widened` | pending | pending | same 32 `gen_ids` as `mlx/f16` |
| `mlx/f32` | `7042` | `19.1290` | `[7042, 30, 2, 198, 2, 1, 9690, 198, ...]` |
| `mlx/affine-8bit` | `7042` | `19.2500` | `[7042, 30, 198, 504, 3575, 282, 4649, 314, ...]` |
| `mlx/affine-6bit` | `7042` | `19.2500` | `[7042, 30, 198, 504, 3575, 282, 4649, 314, ...]` |
| `mlx/affine-4bit` | `7042` | `18.7500` | `[7042, 30, 198, 198, 17872, 42, 1812, 314, ...]` |
| `mlx/mxfp8` | `7042` | `19.3750` | `[7042, 30, 2, 198, 2, 1, 9690, 198, ...]` |
| `mlx/nvfp4` | `7042` | `17.7500` | `[7042, 30, 2, 198, 2, 1, 9690, 198, ...]` |

All 8/8 Wave A variants match `oracles.json` bit-for-bit across all 32 generated tokens on `--device metal`.
