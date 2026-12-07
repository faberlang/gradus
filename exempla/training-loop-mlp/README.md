# training-loop-mlp — the PML4-U6 composed training loop

The bounded-convergence workload for the PML4 phase gate
(`gradus/docs/factory/production-ml-library/pml4-delivery.md` PML4-U6):
a 4×4 two-layer MLP (linear → GELU → linear → MSE), 100 steps, lr 0.1 —
the accepted MLP training-proof shape (`examples/training/mlp`, the pinned
CPU/FMIR oracle).

**Tier**: executed (FMIR stepper). The live executable oracle in `src/main.fab` checks the following six loss pins with relative tolerance `0.00001`:

| Step | Expected loss |
| --- | ---: |
| 0 | 0.964529723454993 |
| 10 | 0.485255903580949 |
| 25 | 0.188347344550551 |
| 50 | 0.029067925935341 |
| 75 | 0.003946774009502 |
| 99 | 0.000734957421819 |

These live pins are distinct from the historical PML4-U6 `src/mlp.proba` trajectory documented below. The 100-step loop runs through the generic record-in/record-out optimizer step (`optimize.sgd_step`) over the 4×4 fixture.

## What the loop composes (the U6 residual from PML4-U5)

| Step | Surface |
| --- | --- |
| Schedule → optimizer-state binding | `schedule.scheduled_rate` feeds `optimize.sgd_step` and `optimize.step_model` each step — the accepted constant lr 0.1 is the schedule `Schedule(0.1, 0, 1, 0.1)` (vertex == end) |
| Shared-layer training path | `mlp.forward_mlp_loss` (loss) + the compiler-generated companion `forward_mlp_loss_backward` (gradients) |
| One forward for both paths | the typed shared `mlp.forward_mlp` IS the forward: `forward_mlp_loss` composes it for training, and every per-step agreement check recomputes the loss from that same typed forward over the same inputs — one definition, and it prints `agree` = true after the loop |
| Per-parameter gradients | `gradient.construct` records (U2): identity + generation = the parameter version at the backward |
| Optimizer steps | Tensor SGD: `optimize.sgd_step` replaces the carried model record. Parameter/checkpoint: `optimize.step_model` validates every slot, then advances the model and optimizer together |
| Per-step metric log | `metrics.metric` (U5): `loss` = the loss (the accepted trajectory); `accuracy` = the documented regression-match rate (`|pred − target| ≤ 0.1` over the 16 output elements), read from the typed shared forward `mlp.forward_mlp` over the current tensor values — the same definition `forward_mlp_loss` composes |
| Checkpoint in/out | `checkpoint.construct_checkpoint` (U5): whole-optimizer state wire (U3 `serialize`) + RNG state + epoch/step; `serialize_checkpoint` → `deserialize_checkpoint` is the resume round-trip (`checkpoint_equal`) |

## Historical PML4-U6 convergence target (accepted oracle, f64 evaluations)

The historical `src/mlp.proba` target asserts the gate `final/initial < 0.1` and the trajectory points below. This is not the live executable oracle; its final loss is `0.017928625511508454`.

| Step | Loss |
| --- | --- |
| 0 | 1.576448169383708 |
| 10 | 0.7815377070077427 |
| 25 | 0.4303461875641296 |
| 50 | 0.13848813116166797 |
| 75 | 0.04746405569680761 |
| 99 | 0.017928625511508454 |

These values are historical PML4-U6 reference values, not the current executable pins.

Convergence ratio `final/initial = 0.01137 < 0.1` (the accepted gate).

## Execution record (train-step-optimizer-call unit 4)

The library-backed composition **executes** on the FMIR stepper.
Library-to-library calls resolve (radix `43c0102ba`). The tensor SGD
update is `optimize.sgd_step` over the 4×4 tensor record. The executable checks the six live pins above; the historical PML4-U6 trajectory remains a separate proba target.

Run: `faber run src/main.fab` from this package (or
`faber run gradus/exempla/training-loop-mlp/src/main.fab` from the
container), with `FABER_LIBRARY_HOME` pointing at `faberlang/`.

## Related

- Seam consumers: `exempla/gradient-seam/`, `exempla/gradient-seam-nolib/`
- Token generation: `exempla/token-generation/`
- Diagnostics: `docs/diagnostics.md`
