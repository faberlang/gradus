# Wave D — GGUF K-Quant Metal Corpus Runner (`SmolLM2-1.7B-Instruct`)

Device-resident Metal runner for the 5 Wave D GGUF K-quant variants of `SmolLM2-1.7B-Instruct` (`Q2_K`, `Q3_K_M`, `Q4_K_M`, `Q5_K_M`, `Q6_K`), using zero-copy GGUF block tensors (`tensor<Q*, [R, Blocks]> ... via le`) and `reduce via sum` Metal GEMV kernels with `0 host syncs` per decode step.

## Usage

```bash
faber run --device metal exempla/quant-corpus-gguf-kquant -- \
  /path/to/smollm2-1.7b-q4_k_m.gguf [format] [--verify]
```

Pass `--verify` to fail closed if `decoded_eos` does not match the pinned oracle string (`oracle_verify=PASS` on match).

## Pinned Metal Oracle Receipts

Prompt: `"The capital of France is"` (greedy, `max_tokens = 32`, `0` host syncs per decode step), compared against `oracles.json`:

| Format | `first_top1` | `first_logit` | `tok/s` | Oracle Match |
| --- | ---: | ---: | ---: | --- |
| `gguf/q2_k` | `7042` | `20.184223` | `0.68` | Exact (`' Paris. The capital of Germany is Berlin. The capital of Ita...'`) |
| `gguf/q3_k_m` | `7042` | `18.747385` | `0.66` | Exact (`' Paris.\n\nThe capital of France is Paris.\n\nThe capital of Fra...'`) |
| `gguf/q4_k_m` | `7042` | `18.754862` | `0.60` | Exact (`' Paris.'`) |
| `gguf/q5_k_m` | `7042` | `18.96427` | `0.60` | Exact (`' Paris.'`) |
| `gguf/q6_k` | `7042` | `19.054813` | `0.60` | Exact (`' Paris.\nThe capital of France is London.\nThe capital of Fran...'`) |
