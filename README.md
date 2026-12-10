<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/gradus-hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/gradus-hero-light.svg" />
  <img alt="Gradus — JAX-shaped autograd and ML library for Faber" src="assets/gradus-hero-light.svg" width="100%" />
</picture>

<p><strong>Faber's native, self-contained library for automatic differentiation, neural-network primitives, quantized weights, inference, and training mechanics.</strong></p>

<p>
  <a href="https://github.com/faberlang/gradus/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/faberlang/gradus/actions/workflows/ci.yml/badge.svg" /></a>
  <a href="https://faberlang.org"><img alt="Faber" src="https://img.shields.io/badge/language-Faber-c48a3a?style=flat-square" /></a>
  <a href="docs/quickstart.md"><img alt="Quickstart" src="https://img.shields.io/badge/docs-quickstart-0284c7?style=flat-square" /></a>
  <a href="#license"><img alt="License: MIT OR Apache-2.0" src="https://img.shields.io/badge/license-MIT%20%2F%20Apache--2.0-334155?style=flat-square" /></a>
</p>

<p>
  <a href="#install"><strong>Install</strong></a> ·
  <a href="#quick-example"><strong>Quick Example</strong></a> ·
  <a href="#architecture"><strong>Architecture</strong></a> ·
  <a href="#status--capabilities"><strong>Status</strong></a> ·
  <a href="#checks"><strong>Checks</strong></a> ·
  <a href="docs/quickstart.md"><strong>Quickstart</strong></a>
</p>

</div>

---

> [!WARNING]
> **Experimental until Faber 2.** APIs change without notice under a clean-break
> posture (no compatibility shims). See
> [`docs/compatibility-policy.md`](docs/compatibility-policy.md).

**Gradus** *(Latin: "step, pace, degree" — the root of gradient)* wraps the
Faber compiler's reverse-mode autograd transform into clean Faber source
contracts.

<table>
<tr>
<td width="50%" valign="top">
<img src="assets/icon-pure.svg" width="28" height="28" align="left" alt="" />

**&nbsp; JAX-Shaped, Not PyTorch-Shaped**

<br/>

Models are pure functions `(params, x) → y` with explicit parameter records. Backward passes are compiler-generated companion functions — never a runtime tape replay.

</td>
<td width="50%" valign="top">
<img src="assets/icon-self.svg" width="28" height="28" align="left" alt="" />

**&nbsp; Self-Contained Faber**

<br/>

Zero imports from Norma or sibling libraries. Import the leaf module that owns the type you use (`gradus:loss`, `gradus:gradient`, `gradus:quant/*`); the façade never re-exports genera.

</td>
</tr>
<tr>
<td width="50%" valign="top">
<img src="assets/icon-neutral.svg" width="28" height="28" align="left" alt="" />

**&nbsp; Device-Neutral Contracts**

<br/>

Gradus describes *what* to compute in pure mathematical contracts. Device residency, kernel fusion, and physical buffers belong to the compiler and host runtimes.

</td>
<td width="50%" valign="top">
<img src="assets/icon-quant.svg" width="28" height="28" align="left" alt="" />

**&nbsp; Model Admission &amp; 39 Quant Formats**

<br/>

Admits GGUF and Safetensors into bounded typed capsules with 39 MLX and GGUF quantization formats (`GroupAffine`, legacy, K-quants, IQ*, ternary) in pure Faber kernels.

</td>
</tr>
</table>

## Install

### Versioned release (recommended)

Install a verified `@faberlang/gradus` release directly with `faber` (`>=1.35.0, <2.0.0`):

```bash
faber library install @faberlang/gradus
```

You can pin a specific version (for example `1.0.0`):

```bash
faber library install @faberlang/gradus@1.0.0
```

Versioned releases are tagged `v<version>` in this repository and published to
[faberlang/releases](https://github.com/faberlang/releases) under
`gradus-v<version>` with deterministic source archives (`.tar.gz`), SHA-256
checksums (`.tar.gz.sha256`), identity manifests (`.identity.json`), and
catalog entries (`gradus.json` on the rolling `catalog` tag). Gradus follows
semantic versioning starting at `1.0.0` (matching `[package].version` in
`faber.toml`).

### From source (local checkout)

For local development against an unreleased checkout, `faber` resolves
`gradus:*` from a **library home** — a directory containing this repository as
`gradus/` (`<library home>/gradus/src/**/*.fab`), passed via
`--library-home <DIR>` or `[paths] library_home` in `faber.toml`.

```bash
mkdir libs && git clone https://github.com/faberlang/gradus libs/gradus
faber doctor --library-home "$PWD/libs"   # library.gradus.availability should be faber-package
faber check --library-home "$PWD/libs" /path/to/your-package
```

> [!IMPORTANT]
> Install the `faber` binary from
> [faberlang/releases](https://github.com/faberlang/releases/releases/latest)
> (docs at [faberlang.org](https://faberlang.org)). Always pass an **absolute
> path** for `--library-home`, and keep only libraries you use inside it (Norma
> is embedded in `faber`; a stale `norma/` checkout beside `gradus/` shadows it).

## Quick Example

Create a minimal package with `faber.toml` and `src/main.fab`, then verify it
with `faber check`:

```fab
import from "gradus:loss" loss

main {
    let tensor<f32, [2, 2]> prediction ← [[1.0, 2.0], [3.0, 4.0]]
    let tensor<f32, [2, 2]> target ← [[1.0, 2.0], [3.0, 3.0]]
    let f32 value ← loss.mse(prediction, target)
    print value
}
```

```bash
faber check --library-home /absolute/path/to/libs .
```

`loss.mse` computes mean squared error over the 2×2 `f32` fixture (`0.25`). For
a numbered learning path and first-open demo per capability, see
[`docs/quickstart.md`](docs/quickstart.md) and
[`exempla/dense-rmsnorm/`](exempla/dense-rmsnorm/).

<details>
<summary>Matching <code>faber.toml</code> and common leaf imports</summary>

**`faber.toml`**
```toml
[package]
name = "hello-gradus"
version = "0.1.0"
edition = "balbus"

[paths]
source = "src"
entry = "main.fab"

[build]
target = "clif"
kind = "bin"

[locale]
locale = "en"
```

**Common leaf imports** (same form as `exempla/*/src/main.fab`)
```fab
import from "gradus:math" math
import from "gradus:tensor" tensor
import from "gradus:gradient" gradient
import from "gradus:optimize" optimize
import from "gradus:loss" loss
```

</details>

## Architecture

Gradus separates decoded `f32` compute carriers (`gradus:tensor`) from opaque
encoded bytes (`gradus:storage`), exposes compiler-generated backward companion
functions through `gradus:gradient`, and draws a hard boundary between
device-neutral ML source and compiler/host execution:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/stack-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/stack-light.svg" />
  <img alt="Gradus Module Architecture: Foundations, Autograd & Training, Neural & Quantization, Admission & Inference separated from Faber Compiler & Host Runtimes" src="assets/stack-light.svg" width="100%" />
</picture>

- **Static-shape surface:** raw `tensor<f32, [shape]>` values, explicit
  parameters, explicit gradients, scalar learning rates, and explicit update
  tuples (`gradus:nn`, `gradus:loss`, `gradus:optimize` `SgdState`,
  `gradus:schedule`, `gradus:random`, `gradus:checkpoint`).
- **Model admission safety:** GGUF metadata and tensor directories cap at 4,096
  entries and individual retained reads at 64 MiB. Gradus retains no path, URL,
  file handle, mapping, or whole-model payload (proofs in
  [`exempla/gguf-manifest/`](exempla/gguf-manifest/) and
  [`exempla/gguf-inspect/`](exempla/gguf-inspect/)).
- **Fail-closed inference invariants:** KV-cache writes fail closed on gap and
  overflow against immutable capacity; cached-attention positions are absolute
  and include the just-written row; stop handling reads
  `GenerationConfig.eog_ids`.

## Status & Capabilities

"Shipped" means committed, compile-validated, and test-pinned. Executed runs are
claim-specific and backed by committed receipts under `exempla/`.

| Layer / Capability | Status | Notes & Receipts |
| --- | --- | --- |
| **Foundations** (`dtype`, `shape`, `tensor`, `storage`, `math`, `random`, `serialize`) | Shipped | Decoded F32 carriers + opaque encoded storage metadata |
| **Autograd & Training** (`gradient`, `loss`, `optimize`, `schedule`, `metrics`, `checkpoint`) | Shipped + executed CPU proof | Direct calls to compiler-generated backward companions (`exempla/gradient-seam`), gradient-record lifecycle, masked next-token CE, and executed 100-step MLP training loop matching the f64 oracle (`0.017928625511508454`) |
| **NN Primitives** (`nn`, `mlp`, `attention`, `transformer`) | Shipped + in-memory proofs | GQA, RoPE, RMSNorm, SwiGLU; several `exempla/dense-*` packages carry executed in-memory proofs |
| **Quantization** (`gradus:quant/*`) | Shipped + Metal/GGUF corpus | 39 formats across Waves A–F: MLX/Safetensors `GroupAffine` (native f16 scales/biases) + GGUF dense, legacy block, K-quants (`q2_k`–`q6_k`), IQ* (`iq1`–`iq4`), and ternary (`tq1_0`, `tq2_0`) |
| **Model Admission** (`model/capsule`, `gguf`, `safetensors`, `config`) | Shipped + real-file receipts | Bounded capsules; `tensor_view.links` binds payloads to manifests |
| **Inference & Speculative Decode** (`decode_dense`, `decode_step`, `cache`, `sampling`, `vocab_selection`, `dspark_drafter`, `speculative`) | Shipped + resident Metal receipts | Metadata-driven typed F32 dense decode, `O(active)` prefix softmax, on-device chunked vocab selection, dFlash GGUF admission, and resident decode exempla (`flint-resident`, `inkling2-resident`, `qwen36-resident`, `slice-a-smollm2-8bit-resident`) |
| **nanoGPT on Shakespeare (CPU)** | Planned | Forcing-function demo (not in-tree yet) |
| **GPU-scale training & broad executed performance** | Not claimed | Depends on compiler and host runtime work; comparator benches pin Apple Silicon Metal/CPU only (no CUDA comparator row yet) |

<details>
<summary>Who Gradus is (and is not yet) for</summary>

**Good fit today:**
- **Faber model authors** building differentiable pure-function models,
  quantized kernels, or inference pipelines over `gradus:*` contracts.
- **Compiler & runtime integrators** validating reverse-mode autograd, Metal/CUDA
  kernel lowering, and bounded model admission through a clean library surface.
- **Early adopters** comfortable with an experimental pre-2.0 library where
  compile-validated contracts lead executed end-to-end training.

**Not yet a fit for:**
- **Production deployment** (clean-break experimental posture until Faber 2).
- **PyTorch-style OOP workflows** (`nn.Module` hierarchies and hidden parameter
  registries are intentionally absent).
- **GPU-scale training** or unverified throughput claims (benchmark method lives
  in [`docs/benchmark-method.md`](docs/benchmark-method.md)).

</details>

<details>
<summary>Repository layout &amp; documentation index</summary>

```text
faber.toml     library provider metadata for faber package resolution
cista.toml     package identity and version metadata
src/           public `gradus:*` Faber modules (`*.fab`, inline `+++ faber test`, `*_test.fab`)
tests/         package integration tests run by `faber test`
exempla/       runnable demos, quant corpora, and resident decode receipts
bench/         benchmark package and append-only baselines (internal)
scripta/       source, compile, and corpus verification helpers (internal)
scripts/       release archive packaging, catalog updater, and unit tests
fixtures/      test corpus fixtures (internal)
docs/          quickstart, API reference, module map, compatibility & benchmark method
assets/        dual-theme architectural SVGs and icons
```

- [`docs/quickstart.md`](docs/quickstart.md) — smallest runnable program and
  guided tour
- [`docs/api-reference.md`](docs/api-reference.md) — public symbol reference
- [`docs/module-map.md`](docs/module-map.md) — leaf module ownership map
- [`docs/compatibility-policy.md`](docs/compatibility-policy.md) — clean-break
  and support rules
- [`docs/internal-surfaces.md`](docs/internal-surfaces.md) — public vs internal
  paths
- [`docs/benchmark-method.md`](docs/benchmark-method.md) — benchmark stage
  ladder and comparability rules

</details>

## Checks

Run the same four gates CI runs from the repository root (with `LIBRARY_HOME`
pointing to the parent directory containing this checkout as `gradus/`):

```bash
./scripta/check-source                              # source & idiom rules
LIBRARY_HOME=<library home> ./scripta/check-compile # library and exempla compile
faber test .                                        # package tests
python3 scripta/check-corpus                        # speculative-decode corpus rows
```

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs these on every
push to `main`, every same-repo pull request, and nightly.

## License

Dual-licensed under either the [Apache License, Version 2.0](LICENSE-APACHE) or
the [MIT License](LICENSE-MIT), at your option.
