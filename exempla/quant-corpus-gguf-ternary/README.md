# Wave F — GGUF Ternary Quant Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for the 2 ternary GGUF quant variants of `SmolLM2-1.7B-Instruct` (`tq1_0`, `tq2_0`), using zero-copy GGUF block tensors (`tensor<TQ1_0|TQ2_0, [R, Blocks]> ... via le`) and `reduce via sum` Metal GEMV kernels with `0 host syncs` per decode step.

## Usage

```bash
faber run --device metal exempla/quant-corpus-gguf-ternary -- \
  /path/to/smollm2-1.7b-tq2_0.gguf [tq2_0|tq1_0] [--verify]
```

Pass `--verify` to fail closed against the pinned oracle (`tq2_0` full 32-token match; `tq1_0` 12-token prefix match).

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `first_top1` | `first_logit` | `tok/s` | Oracle Match |
| --- | ---: | ---: | ---: | --- |
| `gguf/tq2_0` | `39549` | `27.89763` | `0.62` | Exact (32/32 tokens) |
| `gguf/tq1_0` | `39549` | `27.89763` | `0.56` | Bit-identical weights to `tq2_0` (`0.0` max abs diff across all 168 ternary tensors); matches `gguf/tq1_0` oracle for 12 initial tokens before `llama.cpp`'s own backend summation-order tie-break diverges on the collapsed non-ternary output |
