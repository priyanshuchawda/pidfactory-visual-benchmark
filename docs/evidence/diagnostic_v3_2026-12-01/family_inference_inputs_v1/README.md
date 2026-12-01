# Frozen intervention-family model inputs

This development package exports the 24 validated variants from
`generalized_dependency_families_v1` under three separate evidence conditions. Each condition has
its own shuffled request order and unrelated opaque request IDs.

| Condition | Requests | Contents |
|---|---:|---|
| `image_question` | 24 | Question, Boolean response schema, fixed generation settings, PNG file |
| `question_only` | 24 | Question, Boolean response schema, fixed generation settings |
| `graph_question` | 24 | Question, Boolean response schema, fixed generation settings, allowlisted visible graph facts |

The condition directories contain no expected answers, intervention states, family names, oracle
programs, source artifact stems or pair membership. Their `package_manifest.json` files contain
content hashes and the input contract, not the answer key. The separate owner mapping was written
to the ignored local path `runs/family_inference_inputs_v1_owner_key.json`; it is not included in
this evidence directory or Git.

Verify each package with:

```bash
uv run python -c 'from pathlib import Path; from pidfactory.family_package import verify_intervention_family_package; root=Path("docs/evidence/diagnostic_v3_2026-12-01/family_inference_inputs_v1"); [print(verify_intervention_family_package(p)) for p in sorted(root.iterdir()) if p.is_dir()]'
```

Generation command:

```bash
uv run python scripts/export_family_inference_package.py \
  --source docs/evidence/diagnostic_v3_2026-12-01/generalized_dependency_families_v1 \
  --out docs/evidence/diagnostic_v3_2026-12-01/family_inference_inputs_v1 \
  --owner-key runs/family_inference_inputs_v1_owner_key.json \
  --seed 1162
```

The request packages are prepared inputs only. No model inference has been run and no predictions
are present. In the current execution environment, `nvidia-smi`, Kaggle CLI, PyTorch and
Transformers are unavailable. This establishes that inference could not be run locally here; it
does not establish whether an external Kaggle or Colab account has an available accelerator.
No model weights were downloaded and no paid service was started.

Normalized provider outputs can be scored locally after export. Each JSONL row must contain the
opaque `request_id`, a `status` (`ok`, `abstain`, `invalid_response`, or `request_error`), and a
Boolean `answer` only when status is `ok`. Missing request IDs are retained as `not_run`.
The scorer joins these records to the private owner key and reports item accuracy, exact
dependency-pattern agreement, full-family success, variable-specific pivotal/invariant behavior,
and closest simple heuristics. It rejects duplicate or unknown IDs. Never send the owner key to a
model or cloud inference runtime.

Example local scoring command after exporting normalized predictions:

```bash
uv run python scripts/score_family_predictions.py \
  --owner-key runs/family_inference_inputs_v1_owner_key.json \
  --predictions runs/model_predictions/image_question.jsonl \
  --condition image_question \
  --out runs/scored/image_question.json
```

This dataset is developmental and has not received independent answerability review.

Package manifest hashes:

| Condition | SHA-256 |
|---|---|
| `image_question` | `f8a49dc18eb3f91a04ada6141aa9c241da55efe72b378c1b13b12e2c7124eb69` |
| `question_only` | `f06feb66ad86cb920d07917bde8ec676fc740d97553d2882cd2e681e26cb26db` |
| `graph_question` | `b833319a38fc8fb7bafc533e1817e699d7c9e50adae7287dbf85e13559c6254b` |

## Cloud inference handoff

The [Colab notebook](../../../../notebooks/pidfactory_qwen3vl_family_eval_colab.ipynb)
and [answer-free upload bundle](../family_eval_colab_bundle_v1.zip) are prepared. Bundle
SHA-256: `95cc8fc60d9ad5892b62003a942ada9ecf7a0e568d50d2e0cef14a47e456548e`. The bundle includes
the three verified packages and cloud runner; it excludes this README and the private owner key.

To start the run, open the notebook in Colab, choose **Runtime → Change runtime type → GPU**, run
the smoke cell, then the full-run cell. The notebook requests one actual model response per
condition for each model before the 144-request run. It saves outputs incrementally to your
Google Drive. After downloading the output archive, keep the owner key local and score each
model/condition JSONL with `scripts/score_family_predictions.py`.

Kaggle cannot be launched from the current environment: Kaggle CLI and package are absent, and no
Kaggle credential environment variables or local token files are present. If Kaggle is preferred,
the account owner must authenticate with `kaggle auth login` or visit
[Kaggle API settings](https://www.kaggle.com/settings/api), generate a token, and configure it as
a Kaggle Secret or `KAGGLE_API_TOKEN` inside a private notebook/session. Do not paste credentials
into chat or commit them. The Colab notebook is the ready fallback and does not require a Hugging
Face token for these public model repositories.

The model revisions were checked against the Hugging Face model APIs on 2026-12-01. Model cards
identify these repositories as public Apache-2.0 models and show their current Transformers usage:
[2B model card](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct),
[4B model card](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct), and the
[Qwen3-VL Transformers documentation](https://huggingface.co/docs/transformers/model_doc/qwen3_vl).
