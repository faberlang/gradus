# `training-loop-lora`

End-to-end executable exemplar composing `gradus:lora`, `gradus:loss`,
`gradus:optimize`, `gradus:random`, and `gradus:tensor` across 12 prompt-masked
frozen-base LoRA SFT steps.

Verifies:
- Deterministic Kaiming-A / zero-B LoRA initialization (`gradus:lora`)
- Exact zero loss and gradient on prompt-masked rows (`gradus:loss`)
- Frozen-base LoRA forward and adapter-only backward (`gradus:lora`, zero `dW_base` work)
- Global L2 gradient clipping and decoupled AdamW updates (`gradus:optimize`)
- Strict monotonic loss convergence (`loss_end < 0.6 * loss_start`)
- Versioned adapter wire serialization round-trip and `merge_weights` / `unmerge_weights` consistency

## Running

```bash
faber run --device cpu --library-home .. exempla/training-loop-lora
faber run --device metal --library-home .. exempla/training-loop-lora
```
