# SmolLM2-360M-Instruct LoRA SFT Trainer

End-to-end 32-layer frozen-base rank-8 LoRA supervised fine-tuning runner for
`SmolLM2-360M-Instruct` (`BF16` Safetensors) over `gradus:lora_sft`,
`gradus:lora_block`, `gradus:loss`, `gradus:optimize`, `gradus:schedule`, and
`gradus:model/safetensors`.

## Packed Binary Dataset Format

Both `SFT_TRAIN_BIN` and `SFT_VAL_BIN` use a flat little-endian binary layout:

- Header: `<u32 num_records><u32 seq_len>` (`seq_len` in `{64, 512, 1024}`)
- Followed by `num_records` fixed-size records, each containing:
  1. `seq_len` x `i32` `input_ids`
  2. `seq_len` x `i32` `targets`
  3. `seq_len` x `f32` `loss_mask` (`1.0` for assistant completion tokens, `0.0` for prompt/padding)

## Environment Variables

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `SMOL_MODEL_DIR` | Yes | — | Directory containing `config.json` and `model.safetensors` |
| `SFT_TRAIN_BIN` | Yes (when `SFT_STEPS > 0`) | `""` | Packed binary training sequences (streamed per microbatch) |
| `SFT_VAL_BIN` | Required when `SFT_STEPS=0` | `""` | Packed binary validation sequences (must match `seq_len`; streamed up to `SFT_EVAL_LIMIT`) |
| `SFT_STEPS` | No | `50` | Optimizer update steps (`0` = eval-only; requires `SFT_VAL_BIN`) |
| `SFT_GRAD_ACCUM` | No | `4` | Microbatches per optimizer update |
| `SFT_WARMUP` | No | `5` | Linear LR warmup steps |
| `SFT_LR` | No | `0.0002` | Peak AdamW learning rate |
| `SFT_MIN_LR` | No | `0.00002` | Final cosine learning rate |
| `SFT_WD` | No | `0.01` | Decoupled AdamW weight decay |
| `SFT_CLIP` | No | `1.0` | Global L2 gradient clip norm |
| `SFT_ALPHA` | No | `16.0` | LoRA scaling alpha (fixed rank `R = 8`) |
| `SFT_SEED` | No | `42` | Deterministic RNG seed for Kaiming-A init and shuffling |
| `SFT_EVAL_EVERY` | No | `10` | Validation interval in optimizer steps |
| `SFT_EVAL_LIMIT` | No | `0` | Cap on evaluated validation sequences (`0` = all) |
| `SFT_OUT_SAFETENSORS` | No | `""` | Output path for F32 `.safetensors` LoRA adapter checkpoint |

## Usage

```bash
SMOL_MODEL_DIR=/path/to/SmolLM2-360M-Instruct-safetensors \
SFT_TRAIN_BIN=/path/to/train.bin \
SFT_VAL_BIN=/path/to/val.bin \
SFT_OUT_SAFETENSORS=/path/to/adapter.safetensors \
faber run --library-home .. --device metal exempla/lora-sft-smollm2
```
