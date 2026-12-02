"""Run frozen PIDFactory requests through qualified Transformers VLM adapters.

The package contract and response normalization are shared with the original
Qwen runner. Model-specific processors remain isolated in ``load_model``.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import time
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image

_source_root = Path(__file__).resolve().parents[1] / "src"
if _source_root.is_dir():
    sys.path.insert(0, str(_source_root))

from run_qwen3vl_family_eval import (  # noqa: E402
    _load_results,
    _request_text,
    normalize_response,
    verify_package,
)

from pidfactory.model_registry import TRANSFORMERS_MODELS, validate_model_registry  # noqa: E402

MODEL_REGISTRY = {key: TRANSFORMERS_MODELS[key] for key in ("smol2", "phi35")}


def load_model(model_key: str, torch: Any, transformers: Any) -> tuple[Any, Any, dict[str, Any]]:
    """Load one model with its documented model-specific Transformers classes."""
    spec = MODEL_REGISTRY[model_key]
    model_id, revision = spec.model_id, spec.revision
    if model_key == "smol2":
        processor = transformers.AutoProcessor.from_pretrained(
            model_id,
            revision=revision,
        )
        model_class = getattr(transformers, "AutoModelForImageTextToText", None)
        if model_class is None:
            raise RuntimeError("installed Transformers lacks AutoModelForImageTextToText")
        model = model_class.from_pretrained(
            model_id,
            revision=revision,
            torch_dtype=torch.float16,
            device_map="auto",
            low_cpu_mem_usage=True,
            attn_implementation="sdpa",
        ).eval()
        settings = {
            "precision": "float16",
            "quantization": None,
            "attention_implementation": "sdpa",
            "image_processor": "SmolVLM2 AutoProcessor; native configured resize",
            "image_processor_size": processor.image_processor.size,
            "image_processor_max_image_size": processor.image_processor.max_image_size,
            "image_processor_splitting": processor.image_processor.do_image_splitting,
            "trust_remote_code": False,
        }
        return model, processor, settings
    if model_key == "phi35":
        # This checkpoint uses the publisher's Python model/processor code. It is
        # resolved at an immutable commit and was reviewed before enabling here.
        # The pinned publisher implementation still reads the Transformers 4
        # ``Cache.seen_tokens`` attribute, removed from newer Cache releases.
        # Its only use is reading the current sequence length, so provide that
        # documented compatibility alias without changing cache behavior.
        cache_utils = importlib.import_module("transformers.cache_utils")
        cache_base = cache_utils.Cache
        if not hasattr(cache_base, "seen_tokens"):
            cache_base.seen_tokens = property(lambda cache: cache.get_seq_length())
        if not hasattr(cache_base, "get_max_length"):
            cache_base.get_max_length = lambda cache: cache.get_max_cache_shape()
        if not hasattr(cache_base, "get_usable_length"):
            cache_base.get_usable_length = lambda cache, new_seq_length, layer_idx=0: cache.get_seq_length(
                layer_idx=layer_idx
            )
        config = transformers.AutoConfig.from_pretrained(
            model_id,
            revision=revision,
            trust_remote_code=True,
        )
        # The checkpoint JSON defaults to flash_attention_2; the controlled
        # worker has no FlashAttention2 binary, so select the supported eager
        # path explicitly before constructing the pinned model class.
        config._attn_implementation = "eager"
        processor = transformers.AutoProcessor.from_pretrained(
            model_id,
            revision=revision,
            trust_remote_code=True,
            num_crops=1,
        )
        model = transformers.AutoModelForCausalLM.from_pretrained(
            model_id,
            revision=revision,
            trust_remote_code=True,
            config=config,
            torch_dtype=torch.float16,
            device_map="auto",
            low_cpu_mem_usage=True,
            attn_implementation="eager",
        ).eval()
        settings = {
            "precision": "float16",
            "quantization": None,
            "attention_implementation": "eager",
            "image_processor": "Phi-3.5 Vision HD cropper; num_crops=1",
            "trust_remote_code": True,
            "reviewed_remote_code_revision": revision,
            "cache_compatibility": (
                "Cache.seen_tokens aliases get_seq_length and get_max_length aliases "
                "get_max_cache_shape; get_usable_length aliases get_seq_length for pinned code"
            ),
        }
        return model, processor, settings
    raise ValueError(f"unknown model key: {model_key}")


def _run_phi_condition(
    *, model: Any, processor: Any, torch: Any, package_dir: Path,
    output_path: Path, runtime: dict[str, Any], limit: int | None,
) -> dict[str, Any]:
    """Run Phi's documented image-placeholder format with durable JSONL output."""
    manifest, rows = verify_package(package_dir)
    request_ids = {str(row["request_id"]) for row in rows}
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be positive")
        rows = rows[:limit]
        request_ids = {str(row["request_id"]) for row in rows}
    metadata = {
        "model_id": MODEL_REGISTRY["phi35"].model_id,
        "model_revision": MODEL_REGISTRY["phi35"].revision,
        "condition": manifest["input_condition"],
        "request_order_sha256": manifest["request_order_sha256"],
        "precision": "float16",
        "quantization": None,
        "processor_num_crops": 1,
        "prompt_version": "pidfactory_boolean_json_v2_phi_chat_v1",
        "generation": {"do_sample": False, "max_new_tokens": 64},
        "runtime": runtime,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path = output_path.with_suffix(".metadata.json")
    if output_path.exists() and not metadata_path.exists():
        raise ValueError("refusing to resume output without metadata")
    if metadata_path.exists():
        if json.loads(metadata_path.read_text()) != metadata:
            raise ValueError("resume metadata does not match the frozen request contract")
    else:
        metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
    completed = _load_results(output_path, request_ids)
    expected_hash = {
        item["request_id"]: item["request_sha256"] for item in manifest["records"]
    }
    with output_path.open("a" if output_path.exists() else "w", encoding="utf-8") as out:
        for index, row in enumerate(rows, start=1):
            request_id = str(row["request_id"])
            if request_id in completed:
                continue
            result: dict[str, Any] = {
                "request_id": request_id,
                "request_sha256": expected_hash[request_id],
                "status": "request_error",
                "answer": None,
                "raw_response": "",
                "model_id": MODEL_REGISTRY["phi35"].model_id,
                "model_revision": MODEL_REGISTRY["phi35"].revision,
                "input_condition": manifest["input_condition"],
                "native_image_size": None,
                "processor_pixel_values_shape": None,
                "latency_ms": None,
                "error": None,
            }
            inputs = None
            started = time.perf_counter()
            try:
                image = None
                image_prefix = ""
                if manifest["input_condition"] == "image_question":
                    image_bytes = (package_dir / row["image_file"]).read_bytes()
                    with Image.open(BytesIO(image_bytes)) as source:
                        image = source.convert("RGB")
                    result["native_image_size"] = [image.width, image.height]
                    image_prefix = "<|image_1|>\n"
                prompt = (
                    f"<|user|>\n{image_prefix}{_request_text(row)}\n<|end|>\n<|assistant|>\n"
                )
                inputs = processor(prompt, image, return_tensors="pt").to(model.device)
                if "pixel_values" in inputs:
                    result["processor_pixel_values_shape"] = list(inputs["pixel_values"].shape)
                torch.cuda.reset_peak_memory_stats()
                with torch.inference_mode():
                    generated = model.generate(
                        **inputs,
                        do_sample=False,
                        max_new_tokens=64,
                        eos_token_id=processor.tokenizer.eos_token_id,
                    )
                token_ids = generated[:, inputs["input_ids"].shape[-1] :]
                raw = processor.batch_decode(
                    token_ids, skip_special_tokens=True,
                    clean_up_tokenization_spaces=False,
                )[0].strip()
                status, answer, parsed = normalize_response(raw)
                result.update({
                    "status": status,
                    "answer": answer,
                    "raw_response": raw,
                    "parsed_json": parsed,
                    "cuda_peak_memory_allocated_bytes": torch.cuda.max_memory_allocated(),
                })
            except Exception as error:  # preserve failed requests; do not substitute answers
                result["error"] = f"{type(error).__name__}: {error}"
                torch.cuda.empty_cache()
            result["latency_ms"] = round((time.perf_counter() - started) * 1000)
            out.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
            out.flush()
            os.fsync(out.fileno())
            del inputs
            torch.cuda.empty_cache()
            print(f"phi35 {index}/{len(rows)} {request_id} {result['status']}", flush=True)
    return {"condition": manifest["input_condition"], "selected": len(rows), "output": str(output_path)}


def _run_smol_condition(
    *, model: Any, processor: Any, torch: Any, package_dir: Path,
    output_path: Path, runtime: dict[str, Any], limit: int | None,
) -> dict[str, Any]:
    """Run SmolVLM2's documented chat-template plus separate image-list input."""
    manifest, rows = verify_package(package_dir)
    request_ids = {str(row["request_id"]) for row in rows}
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be positive")
        rows = rows[:limit]
        request_ids = {str(row["request_id"]) for row in rows}
    metadata = {
        "model_id": MODEL_REGISTRY["smol2"].model_id,
        "model_revision": MODEL_REGISTRY["smol2"].revision,
        "condition": manifest["input_condition"],
        "request_order_sha256": manifest["request_order_sha256"],
        "precision": "float16",
        "quantization": None,
        "prompt_version": "pidfactory_boolean_json_v2_smol_chat_v1",
        "generation": {"do_sample": False, "max_new_tokens": 64},
        "runtime": runtime,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path = output_path.with_suffix(".metadata.json")
    if output_path.exists() and not metadata_path.exists():
        raise ValueError("refusing to resume output without metadata")
    if metadata_path.exists():
        if json.loads(metadata_path.read_text()) != metadata:
            raise ValueError("resume metadata does not match the frozen request contract")
    else:
        metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
    completed = _load_results(output_path, request_ids)
    expected_hash = {
        item["request_id"]: item["request_sha256"] for item in manifest["records"]
    }
    with output_path.open("a" if output_path.exists() else "w", encoding="utf-8") as out:
        for index, row in enumerate(rows, start=1):
            request_id = str(row["request_id"])
            if request_id in completed:
                continue
            result: dict[str, Any] = {
                "request_id": request_id,
                "request_sha256": expected_hash[request_id],
                "status": "request_error",
                "answer": None,
                "raw_response": "",
                "model_id": MODEL_REGISTRY["smol2"].model_id,
                "model_revision": MODEL_REGISTRY["smol2"].revision,
                "input_condition": manifest["input_condition"],
                "native_image_size": None,
                "processor_pixel_values_shape": None,
                "latency_ms": None,
                "error": None,
            }
            inputs = None
            started = time.perf_counter()
            try:
                image = None
                content: list[dict[str, str]] = []
                if manifest["input_condition"] == "image_question":
                    image_bytes = (package_dir / row["image_file"]).read_bytes()
                    with Image.open(BytesIO(image_bytes)) as source:
                        image = source.convert("RGB")
                    result["native_image_size"] = [image.width, image.height]
                    content.append({"type": "image"})
                content.append({"type": "text", "text": _request_text(row)})
                messages = [{"role": "user", "content": content}]
                prompt = processor.apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=True
                )
                inputs = processor(
                    text=prompt,
                    images=[image] if image is not None else None,
                    return_tensors="pt",
                ).to(model.device)
                if "pixel_values" in inputs:
                    result["processor_pixel_values_shape"] = list(inputs["pixel_values"].shape)
                torch.cuda.reset_peak_memory_stats()
                with torch.inference_mode():
                    generated = model.generate(
                        **inputs, do_sample=False, max_new_tokens=64
                    )
                tokens = generated[:, inputs["input_ids"].shape[-1] :]
                raw = processor.batch_decode(
                    tokens, skip_special_tokens=True,
                    clean_up_tokenization_spaces=False,
                )[0].strip()
                status, answer, parsed = normalize_response(raw)
                result.update({
                    "status": status,
                    "answer": answer,
                    "raw_response": raw,
                    "parsed_json": parsed,
                    "cuda_peak_memory_allocated_bytes": torch.cuda.max_memory_allocated(),
                })
            except Exception as error:  # preserve failures and continue through the frozen list
                result["error"] = f"{type(error).__name__}: {error}"
                torch.cuda.empty_cache()
            result["latency_ms"] = round((time.perf_counter() - started) * 1000)
            out.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
            out.flush()
            os.fsync(out.fileno())
            del inputs
            torch.cuda.empty_cache()
            print(f"smol2 {index}/{len(rows)} {request_id} {result['status']}", flush=True)
    return {"condition": manifest["input_condition"], "selected": len(rows), "output": str(output_path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", choices=tuple(MODEL_REGISTRY), required=True)
    parser.add_argument(
        "--condition",
        choices=("all", "image_question", "question_only", "graph_question"),
        default="all",
    )
    parser.add_argument("--limit", type=int)
    parser.add_argument("--label", default="smoke")
    args = parser.parse_args()

    torch = importlib.import_module("torch")
    transformers = importlib.import_module("transformers")
    if not torch.cuda.is_available():
        raise SystemExit("CUDA GPU is required; no predictions were attempted.")
    validate_model_registry()
    spec = MODEL_REGISTRY[args.model]
    model_id, revision = spec.model_id, spec.revision
    devices = [
        {
            "name": torch.cuda.get_device_properties(i).name,
            "total_memory_bytes": torch.cuda.get_device_properties(i).total_memory,
        }
        for i in range(torch.cuda.device_count())
    ]
    model, processor, model_settings = load_model(args.model, torch, transformers)
    runtime = {
        "python_version": sys.version,
        "torch_version": torch.__version__,
        "cuda_version": torch.version.cuda,
        "transformers_version": transformers.__version__,
        "gpu_devices": devices,
        "device_map": "auto",
        "model_device_map": getattr(model, "hf_device_map", None),
        "model_settings": model_settings,
        "model_architecture": spec.architecture,
        "model_license": spec.license,
    }
    conditions = (
        ("image_question", "question_only", "graph_question")
        if args.condition == "all"
        else (args.condition,)
    )
    results = []
    for condition in conditions:
        package = args.package_root / condition
        verify_package(package)
        runner = _run_phi_condition if args.model == "phi35" else _run_smol_condition
        result = runner(
            model=model,
            processor=processor,
            torch=torch,
            package_dir=package,
            output_path=args.out / args.model / args.label / f"{condition}.jsonl",
            runtime=runtime,
            limit=args.limit,
        )
        results.append(result)
    summary = {
        "model_key": args.model,
        "model_id": model_id,
        "model_revision": revision,
        "runtime": runtime,
        "results": results,
    }
    summary_path = args.out / args.model / args.label / "run_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2), flush=True)
    del model, processor
    torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
