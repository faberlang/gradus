#!/usr/bin/env python3
"""Check scratch cleanup after a successful digest and a staging write failure."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
home = os.environ.get("LIBRARY_HOME")
if not home:
    raise SystemExit("snapshot-scratch: set LIBRARY_HOME to the Gradus/Norma library home")

with tempfile.TemporaryDirectory(prefix="snapshot-failure-test-") as temp:
    temp = Path(temp)
    (temp / "snapshot.fab").write_bytes((root / "exempla/lora-sft-smollm2/src/snapshot.fab").read_bytes())
    (temp / "main.fab").write_text('''+++ toml
locale = "en"
+++ faber
import from "./snapshot" let snap
main {
    do {
        let string hash ← snap.digest_captured("abc" ↦ list<b8>)
        assert hash ≡ "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        print "snapshot digest observed"
    }
    catch err {
        assert err ≡ "lora_sft_smollm2: cannot stage captured bytes for hashing"
        print "snapshot staging failure observed"
    }
}
''')
    # Fail the write after the directory was created, leaving a partial staging
    # artifact behind. The implementation must remove the whole directory.
    fake = temp / "mktemp"
    fake.write_text('''#!/bin/sh
dir=$(/usr/bin/mktemp -d) || exit 1
printf '%s' "$dir" > "$SCRATCH_RECEIPT"
if [ "$FAIL_STAGE" = 1 ]; then mkdir "$dir/snapshot.bin"; fi
printf '%s\\n' "$dir"
''')
    fake.chmod(0o755)
    env = os.environ.copy()
    env.update(PATH=str(temp) + os.pathsep + env["PATH"], SCRATCH_RECEIPT=str(temp / "receipt"))
    for fail in (False, True):
        env["FAIL_STAGE"] = "1" if fail else "0"
        result = subprocess.run([env.get("FABER_BIN", "faber"), "run", "--library-home", home,
                                 str(temp / "main.fab")], env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(result.stdout, end="")
        result.check_returncode()
        expected = "snapshot staging failure observed" if fail else "snapshot digest observed"
        assert expected in result.stdout
        scratch = Path((temp / "receipt").read_text())
        assert not scratch.exists(), f"scratch directory leaked: {scratch}"
    print("snapshot-scratch: ok (success and write failure cleaned)")
