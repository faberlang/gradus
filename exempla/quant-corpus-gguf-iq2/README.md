# Wave E (Part 2) — GGUF IQ2 Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for `gguf/iq2_s`, `gguf/iq2_xs`, and `gguf/iq2_xxs` (`SmolLM2-1.7B-Instruct`), supporting `Q2_K`, `IQ3_S`, `IQ2_XS`, and `IQ2_XXS` projections with `Q5_K` tied `token_embd.weight` and `0 host syncs` per decode step.

## Usage

```bash
faber run --device metal exempla/quant-corpus-gguf-iq2 -- \
  /path/to/smollm2-1.7b-iq2_s.gguf [iq2_s|iq2_xs|iq2_xxs] [--verify]
```

Pass `--verify` to fail closed if `decoded_eos` does not match the pinned oracle string (`oracle_verify=PASS` on match).

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `first_top1` | `first_logit` | `tok/s` | Oracle Match |
| --- | ---: | ---: | ---: | --- |
| `gguf/iq2_s` | `7042` | `15.210259` | `0.56` | Exact (`' Paris.\nThe capital of France is Paris.\nThe capital of Franc...'`) |
| `gguf/iq2_xs` | `7042` | `16.449493` | `0.61` | Exact (`' Paris. 3. The capital of France is Paris. 4. The capital of...'`) |
| `gguf/iq2_xxs` | `7042` | `17.579975` | `0.61` | Exact (`' Paris, however, the capital of France is Paris.'`) |
