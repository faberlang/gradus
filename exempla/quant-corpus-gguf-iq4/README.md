# Wave E (Part 1) — GGUF IQ4 Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for `gguf/iq4_nl` and `gguf/iq4_xs` (`SmolLM2-1.7B-Instruct`), using zero-copy GGUF block tensors (`tensor<IQ4_NL|IQ4_XS, [R, Blocks]> ... via le`) and `reduce via sum` Metal GEMV kernels with `0 host syncs` per decode step.

## Usage

```bash
faber run --device metal exempla/quant-corpus-gguf-iq4 -- \
  /path/to/smollm2-1.7b-iq4_nl.gguf [iq4_nl|iq4_xs] [--verify]
```

Pass `--verify` to fail closed if `decoded_eos` does not match the pinned oracle string (`oracle_verify=PASS` on match).

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `first_top1` | `first_logit` | `tok/s` | Oracle Match |
| --- | ---: | ---: | ---: | --- |
| `gguf/iq4_nl` | `7042` | `20.036839` | `0.63` | Exact (`' Paris.\n\nThe capital of France is Paris.\n\nThe sentence "The ...'`) |
| `gguf/iq4_xs` | `7042` | `19.924614` | `0.66` | Exact (`' Paris.\n\nThe capital of France is Paris.\n\nThe sentence "The ...'`) |
