#!/usr/bin/env python3
"""Exercise widened admission through the CLI with sparse Safetensors checkpoints."""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
RUNNER = ROOT / 'exempla/quant-corpus-runner'
LIBRARY_HOME = os.environ.get('LIBRARY_HOME', str(ROOT.parent))


def checkpoint(path, changed=None, shape_change=False, missing=None):
    config = dict(model_type='llama', hidden_size=2048, num_hidden_layers=2,
                  num_attention_heads=32, num_key_value_heads=32,
                  intermediate_size=8192, vocab_size=49152)
    (path / 'config.json').write_text(json.dumps(config))
    tensors = [('model.embed_tokens.weight', [49152, 2048])]
    for layer in range(2):
        base = f'model.layers.{layer}'
        tensors += [(f'{base}.self_attn.{p}_proj.weight', [2048, 2048]) for p in ('q', 'k', 'v', 'o')]
        tensors += [(f'{base}.mlp.{p}_proj.weight', [8192, 2048]) for p in ('gate', 'up')]
        tensors += [(f'{base}.mlp.down_proj.weight', [2048, 8192])]
    header, offset = {}, 0
    for name, shape in tensors:
        if name == missing:
            continue
        length = shape[0] * shape[1] * 2
        if name == changed and shape_change:
            shape = [shape[1], shape[0]]
        header[name] = {'dtype': 'BF16' if name == changed and not shape_change else 'F16',
                        'shape': shape, 'data_offsets': [offset, offset + length]}
        offset += length
    data = json.dumps(header, separators=(',', ':')).encode()
    data += b' ' * (-len(data) % 8)
    with (path / 'model.safetensors').open('wb') as f:
        f.write(struct.pack('<Q', len(data)) + data)
        f.truncate(8 + len(data) + offset)


class Admission(unittest.TestCase):
    def run_case(self, changed=None, shape_change=False, missing=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            checkpoint(path, changed, shape_change, missing)
            result = subprocess.run(['faber', 'run', '--library-home', LIBRARY_HOME,
                                     str(RUNNER), '--', str(path), '--format', 'f16-widened'],
                                    text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
            result.fixture_dir = path
            return result

    def test_valid_reaches_tokenizer(self):
        result = self.run_case()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(f'quant_corpus: cannot read tokenizer files in {result.fixture_dir}', result.stdout)

    def test_bf16_embedding(self):
        name = 'model.embed_tokens.weight'
        result = self.run_case(name)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f'tensor {name}: expected F16 [49152, 2048], declared BF16 [49152, 2048]', result.stdout)

    def test_bf16_later_projection(self):
        name = 'model.layers.1.mlp.down_proj.weight'
        result = self.run_case(name)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f'tensor {name}: expected F16 [2048, 8192], declared BF16 [2048, 8192]', result.stdout)

    def test_wrong_shape_same_size(self):
        name = 'model.layers.1.mlp.down_proj.weight'
        result = self.run_case(name, shape_change=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f'tensor {name}: expected F16 [2048, 8192], declared F16 [8192, 2048]', result.stdout)

    def test_missing(self):
        name = 'model.layers.1.self_attn.v_proj.weight'
        result = self.run_case(missing=name)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f'tensor {name} is missing', result.stdout)


if __name__ == '__main__':
    unittest.main()
