# training-bench-metal — the 4×4 MLP training loop, timed on Metal

The `exempla/training-loop-mlp` workload (4×4 two-layer MLP, 100 steps, lr 0.1)
with each step's forward, backward and SGD update dispatched as device kernels,
timed over the loop, and checked against the loss-pin oracle. Vivi need
`8220e2c1`.

```bash
cd gradus
faber run --device metal --stats-file STATS.json \
    --library-home "$(cd .. && pwd)" exempla/training-bench-metal
```

Use an absolute `--library-home`: a relative `..` fails with
`cannot read manifest at 'gradus' resolved against '..'`.

## Output

```text
train_steps_per_s <median steps/s over the timed loops>
train_loop_ms_median <median ms for one 100-step loop>
train_repeats 7
train_final_loss_pin99 <loss at step 99>
train_max_pin_rel_error <worst relative error over the six pins>
train_checkpoint_round_trip true
train_ok true
```

A wrong loss trajectory, a step-0 mismatch against the library, or a failed
checkpoint round-trip prints `FAIL <reason>` and exits 1.

## Package test cases (no Metal needed)

The manifest pins the CPU device route, so the three `+++ faber test` cases in
`src/main.fab` run without hardware flags. Two drive `train_small_trace` — the
same fused-step loop the timed run times — and assert the six loss pins and the
checkpoint round-trip; the third checks the pin scan against NaN and large errors:

```bash
faber test --library-home "$(cd .. && pwd)" exempla/training-bench-metal
```

They run only through an explicit `faber test` (CI tests the root package), and
they are structural coverage of the shared step, not a numerical fusion
detector: the fused and unfused update forms report the same f32 losses.

Because the pin exists, a bare `faber run exempla/training-bench-metal`
executes on the CPU route and reports CPU timings under the same `train_*`
labels. Quote a throughput only from a `--device metal` run — the CLI overrides
the pin. The numbers below were measured on Metal before the shared-step
extraction; the per-step dispatch count (four fused update kernels, not eight)
is unchanged.

## Metal dispatch

`--stats-file` records `device.runtime.launch_count` (15025 for one run: 18
launches per step across the forward, the backward companion, and the four
`optimize.axpy` update kernels, plus the step-0 parity calls). Without
a kernel, `--device metal` stops with `E_DEVICE_NONE_ADMITTED`.

## Tolerance

The pins are f64; Metal is f32. Measured worst pin error is 4.9e-8 on the MIR
runner and 3.7e-7 on Metal. The in-program tolerance is 1e-5 relative.

## Why a carried loss function

`mlp.forward_mlp_loss` is generic. A generic `@ kernel` that also carries
`@ radix backward` fails at the companion call with `generic AIR definition has
no analyzed template`, and a kernel cannot call a non-kernel function
(`lane kernel statement other than assign: Call`). So `main.fab` carries the
same seven-line composition at the concrete 4×4 shape, and checks its step-0
loss and gradients against the library on the host. A tensor-by-scalar lift
(`g * lr`) does not lower to Metal (`TensorLift(Mul)`), so the update goes
through the library's `optimize.axpy`, whose kernel takes the f32 rate as a
plain operand.

## Large mode (`-- large`)

The same composition at 512×512. It passes its step-0 parity gate on Metal on
Faber 1.28.0: the 100-step loop reports first/final losses
`0.3077865 → 0.25390896`, the first matching the host library's f64
`0.30778653`. Median loop time on an M5 Max is 77.39 ms with the fused
`optimize.axpy` updates (81.43 ms with the separate multiply and subtract
updates), so its steps per second may be quoted.

History: an earlier radix released a fused AIR forward that returned a wrong
loss on Metal for matrix extents of 32 and above, which showed up here as

```text
FAIL large step-0 loss device 0.3036192 library 0.30778652
```

The f64 value is 0.30778653, and the MIR runner and the unfused Metal kernels
agreed with it. That failure does not reproduce on Faber 1.28.0.
