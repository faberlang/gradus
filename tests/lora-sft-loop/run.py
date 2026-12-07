#!/usr/bin/env python3
"""Run the SmolLM2 driver over a two-record epoch; requires BF16 model files."""
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
model = os.environ.get("SMOL_MODEL_DIR")
if not model:
    raise SystemExit("lora-sft-loop: set SMOL_MODEL_DIR to the BF16 SmolLM2 model directory")

with tempfile.TemporaryDirectory(prefix="gradus-sft-loop-") as tmp:
    tmp = Path(tmp)
    # The third update necessarily starts the next epoch (one record/update).
    def dataset(path, records):
        with path.open("wb") as f:
            f.write(struct.pack("<II", len(records), 64))
            for token, valid in records:
                ids = [token] * 64
                targets = [token + 1] * 64
                mask = [1.0] * valid + [0.0] * (64 - valid)
                f.write(struct.pack("<64i64i64f", *ids, *targets, *mask))

    dataset(tmp / "train.bin", [(10, 64), (20, 32)])
    dataset(tmp / "val.bin", [(10, 64)])
    (tmp / "gradus").symlink_to(root, target_is_directory=True)
    # Norma is provided by the sibling Radix checkout unless explicitly supplied.
    if "LIBRARY_HOME" in os.environ:
        home = os.environ["LIBRARY_HOME"]
    else:
        (tmp / "norma").symlink_to(root.parent / "faberlang/radix/lib/norma", target_is_directory=True)
        home = str(tmp)
    env = os.environ.copy()
    env.update(SMOL_MODEL_DIR=model, SFT_TRAIN_BIN=str(tmp / "train.bin"),
               SFT_VAL_BIN=str(tmp / "val.bin"), SFT_OUT_SAFETENSORS="",
               SFT_STEPS="3", SFT_GRAD_ACCUM="1", SFT_WARMUP="0",
               SFT_LR="0.0002", SFT_MIN_LR="0.0002", SFT_WD="0.01",
               SFT_CLIP="1.0", SFT_ALPHA="16", SFT_SEED="42",
               SFT_EVAL_EVERY="2", SFT_EVAL_LIMIT="0")
    command = [os.environ.get("FABER_BIN", "faber"), "run", "--library-home", home,
               "--device", os.environ.get("SFT_TEST_DEVICE", "metal"),
               str(root / "exempla/lora-sft-smollm2")]
    result = subprocess.run(command, env=env, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    print(result.stdout, end="")
    result.check_returncode()
    events = []
    losses = []
    valid_tokens = []
    for line in result.stdout.splitlines():
        match = re.match(r"^eval step=(\d+) val_loss=(\S+)", line)
        if match:
            events.append(("eval", int(match[1])))
            losses.append(float(match[2]))
        match = re.match(r"^step=(\d+) lr=\S+ train_loss=(\S+) grad_norm=\S+ valid_toks=(\d+)", line)
        if match:
            events.append(("train", int(match[1])))
            assert math.isfinite(float(match[2])), line
            valid_tokens.append(int(match[3]))
    assert events == [("eval", 0), ("train", 1), ("train", 2), ("eval", 2),
                      ("train", 3), ("eval", 3)], events
    assert sorted(valid_tokens[:2]) == [32, 64] and valid_tokens[2] in (32, 64), valid_tokens
    assert all(math.isfinite(loss) for loss in losses), losses
    assert losses[0] != losses[1] and losses[1] != losses[2], losses
    print("lora-sft-loop: ok (epoch boundary and evaluation schedule)")
