# split_checkpoints.py: give each saved checkpoint its own loadable adapter folder
import shutil
import sys
from pathlib import Path

run_dir = Path(sys.argv[1])                     # e.g. adapters/run1
for ckpt in sorted(run_dir.glob("*_adapters.safetensors")):
    step = int(ckpt.name.split("_")[0])         # "0001000_adapters..." -> 1000
    out = run_dir.parent / f"{run_dir.name}_step{step}"
    out.mkdir(exist_ok=True)
    shutil.copy(ckpt, out / "adapters.safetensors")
    shutil.copy(run_dir / "adapter_config.json", out / "adapter_config.json")
    print(f"{ckpt.name} -> {out}")