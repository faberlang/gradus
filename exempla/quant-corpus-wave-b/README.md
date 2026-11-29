# Wave B — Safetensors / MLX Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for the 5 Wave B Safetensors / MLX formats of `SmolLM2-1.7B-Instruct` (`affine-5bit`, `affine-3bit`, `affine-2bit`, `mixed-2-6`, `mxfp4`), with `0 host syncs` per decode step and fail-closed `--verify` against pinned `oracles.json` token sequences.

## Usage

```bash
faber run --device metal exempla/quant-corpus-wave-b -- \
  /path/to/SmolLM2-1.7B-Instruct/mlx/mxfp4 --tokenizer-dir /path/to/base-bf16 [--format <fmt>] [--verify]
```

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `first_top1` | `first_logit` | `gen_ids[0..8]` |
| --- | ---: | ---: | --- |
| `mlx/affine-5bit` | `7042` | `18.7500` | `[7042, 30, 198, 198, 57, 1135, 253, 1443, ...]` |
| `mlx/affine-3bit` | `7042` | `22.3750` | `[7042, 30, 378, 3432, 359, 4248, 327, 480, ...]` |
| `mlx/affine-2bit` | `47689` | `16.3750` | `[47689, 28895, 40238, 28895, 38217, 12446, 35530, 40238, ...]` |
| `mlx/mixed-2-6` | `441` | `19.2500` | `[441, 3616, 314, 253, 1887, 260, 2540, 99, ...]` |
| `mlx/mxfp4` | `7042` | `18.7500` | `[7042, 30, 260, 2240, 282, 2606, 30, 2, ...]` |

All 5/5 Wave B variants match `oracles.json` bit-for-bit across all 32 generated tokens on `--device metal`.
