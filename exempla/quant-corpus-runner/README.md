# Wave A — Safetensors / MLX Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for the 8 Wave A Safetensors / MLX formats of `SmolLM2-1.7B-Instruct` (`f32`, `f16`, `bf16`, `affine-8bit`, `affine-6bit`, `affine-4bit`, `mxfp8`, `nvfp4`), with `0 host syncs` per decode step and fail-closed `--verify` against pinned `oracles.json` token sequences.

## Usage

```bash
faber run --device metal exempla/quant-corpus-runner -- \
  /path/to/SmolLM2-1.7B-Instruct/base-bf16 [--tokenizer-dir /path/to/base-bf16] [--format <fmt>] [--verify]
```

For an F16 model, opt in with `--format f16-widened` to widen the seven projection matrices per layer at admission and use tiled F32 projections. These matrices occupy twice their native F16 resident bytes; the embedding remains F16. `resident_bytes` reports projection bytes only, not total model or peak memory. Metal performance and oracle parity for this route remain to be measured.

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `first_top1` | `first_logit` | `gen_ids[0..8]` |
| --- | ---: | ---: | --- |
| `base-bf16` | `7042` | `19.1250` | `[7042, 30, 2, 198, 2, 1, 9690, 198, ...]` |
| `mlx/f16` | `7042` | `19.1250` | `[7042, 30, 2, 198, 2, 1, 9690, 198, ...]` |
| `mlx/f32` | `7042` | `19.1290` | `[7042, 30, 2, 198, 2, 1, 9690, 198, ...]` |
| `mlx/affine-8bit` | `7042` | `19.2500` | `[7042, 30, 198, 504, 3575, 282, 4649, 314, ...]` |
| `mlx/affine-6bit` | `7042` | `19.2500` | `[7042, 30, 198, 504, 3575, 282, 4649, 314, ...]` |
| `mlx/affine-4bit` | `7042` | `18.7500` | `[7042, 30, 198, 198, 17872, 42, 1812, 314, ...]` |
| `mlx/mxfp8` | `7042` | `19.3750` | `[7042, 30, 2, 198, 2, 1, 9690, 198, ...]` |
| `mlx/nvfp4` | `7042` | `17.7500` | `[7042, 30, 2, 198, 2, 1, 9690, 198, ...]` |

All 8/8 Wave A variants match `oracles.json` bit-for-bit across all 32 generated tokens on `--device metal`.
