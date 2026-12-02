"""Private Kaggle worker for a pinned InternVL3.5 adapter smoke run."""

from __future__ import annotations

import hashlib
import importlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zipfile import ZipFile

BUNDLE_SHA256 = "d00583b6a194419a9d4b02726c1d8d58fceef2c9d175a1029cea90678cf60848"
INPUT_ROOT = Path("/kaggle/input")
WORK = Path("/kaggle/working/pidfactory_internvl35")
EXTRACT = Path("/kaggle/working/pidfactory_internvl_bundle")
PHASE = "internvl35_smoke_v1"


def _find_input() -> tuple[Path, Path]:
    bundles = sorted(INPUT_ROOT.rglob("family_eval_colab_bundle_v1.zip"))
    for bundle in bundles:
        actual = hashlib.sha256(bundle.read_bytes()).hexdigest()
        if actual != BUNDLE_SHA256:
            raise ValueError(f"frozen inference bundle hash mismatch: {actual}")
        if EXTRACT.exists():
            shutil.rmtree(EXTRACT)
        EXTRACT.mkdir(parents=True)
        with ZipFile(bundle) as archive:
            archive.extractall(EXTRACT)
        package = EXTRACT / "family_inference_inputs_v1"
        runner = EXTRACT / "scripts" / "run_multimodel_family_eval.py"
        if package.is_dir() and runner.is_file():
            return package, runner
    raise FileNotFoundError("verified frozen inference bundle was not attached to the kernel")


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    package, runner = _find_input()
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("Kaggle worker has no CUDA device; no inference was run")
    gpu_devices = [
        {
            "name": torch.cuda.get_device_properties(i).name,
            "total_memory_bytes": torch.cuda.get_device_properties(i).total_memory,
        }
        for i in range(torch.cuda.device_count())
    ]
    installs = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--quiet",
            "--no-deps",
            "transformers==4.57.1",
            "tokenizers==0.22.1",
            "huggingface_hub==0.36.0",
            "timm==1.0.15",
            "einops==0.8.1",
        ],
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    (WORK / "dependency_install.log").write_text(installs.stdout, encoding="utf-8")
    if installs.returncode:
        raise RuntimeError(f"pinned adapter dependencies failed: {installs.stdout[-3000:]}")
    transformers = importlib.import_module("transformers")
    accelerate = importlib.import_module("accelerate")
    runtime = {
        "phase": PHASE,
        "bundle_sha256": BUNDLE_SHA256,
        "torch_version": torch.__version__,
        "cuda_version": torch.version.cuda,
        "transformers_version": transformers.__version__,
        "accelerate_version": accelerate.__version__,
        "python_version": sys.version,
        "gpu_devices": gpu_devices,
        "model_id": "OpenGVLab/InternVL3_5-8B-Instruct",
        "model_revision": "27506812aa9914804018996329e895977ee2d0c8",
        "precision": "float16",
        "quantization": None,
        "device_map": "auto",
        "attention_implementation": "eager",
        "remote_code_revision_pinned": True,
        "request_limit_per_condition": 2,
    }
    (WORK / "runtime.json").write_text(json.dumps(runtime, indent=2) + "\n")
    sys.path.insert(0, str(runner.parent))
    command = [
        sys.executable,
        str(runner),
        "--package-root",
        str(package),
        "--out",
        str(WORK),
        "--model",
        "internvl35_8b",
        "--label",
        PHASE,
        "--condition",
        "all",
        "--limit",
        "2",
    ]
    started = time.time()
    run = subprocess.run(command, check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (WORK / "inference.log").write_text(run.stdout, encoding="utf-8")
    summary = {
        "phase": PHASE,
        "started_unix": started,
        "finished_unix": time.time(),
        "returncode": run.returncode,
        "runtime": runtime,
        "log_tail": run.stdout[-8000:],
    }
    (WORK / "smoke_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("SMOKE_SUMMARY", json.dumps(summary), flush=True)
    if run.returncode:
        raise RuntimeError("InternVL3.5 smoke inference failed; see inference.log")


if __name__ == "__main__":
    main()
