# Wave E (Part 1) — GGUF IQ3 Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for `gguf/iq3_s` and `gguf/iq3_xxs` (`SmolLM2-1.7B-Instruct`), supporting `IQ3_S`, `IQ3_XXS`, and `IQ2_S` projections with `Q5_K`/`Q6_K` tied `token_embd.weight` and `0 host syncs` per decode step.

## Usage

```bash
faber run --device metal exempla/quant-corpus-gguf-iq3 -- \
  /path/to/smollm2-1.7b-iq3_s.gguf [iq3_s|iq3_xxs] [--verify]
```

Pass `--verify` to fail closed if `decoded_eos` does not match the pinned oracle string (`oracle_verify=PASS` on match).

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `first_top1` | `first_logit` | `tok/s` | Oracle Match |
| --- | ---: | ---: | ---: | --- |
| `gguf/iq3_s` | `7042` | `16.764538` | `0.60` | Exact (`' Paris."\n\nThe first step is to identify the key elements of ...'`) |
| `gguf/iq3_xxs` | `7042` | `16.51131` | `0.62` | Exact (`' Paris.\n\nThe capital of France is Paris.\n\nThe capital of Fra...'`) |
