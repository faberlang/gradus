# Wave E (Part 2) — GGUF IQ1 Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for `gguf/iq1_s` and `gguf/iq1_m` (`SmolLM2-1.7B-Instruct`), supporting `Q2_K`, `IQ2_XXS`, `IQ1_S`, and `IQ1_M` projections with `Q5_K` tied `token_embd.weight` and `0 host syncs` per decode step.

## Usage

```bash
faber run --device metal exempla/quant-corpus-gguf-iq1 -- \
  /path/to/smollm2-1.7b-iq1_s.gguf [iq1_s|iq1_m] [--verify]
```

Pass `--verify` to fail closed if `decoded_eos` does not match the pinned oracle string (`oracle_verify=PASS` on match).

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `first_top1` | `first_logit` | `tok/s` | Oracle Match |
| --- | ---: | ---: | ---: | --- |
| `gguf/iq1_s` | `42` | `15.93548` | `0.59` | Exact (`':  beard, theearchers and coc, the capital of the population...'`) |
| `gguf/iq1_m` | `3807` | `15.440326` | `0.61` | Exact (`' located in Paris, 211 is located in Paris, France.\n\nParis i...'`) |
