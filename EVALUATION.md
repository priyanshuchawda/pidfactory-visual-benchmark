# Model evaluation protocol

[Documentation](docs/README.md)

PIDFactory evaluates model responses against executable reference answers. Generation and inference are independent: a model does not create or validate its own answer key.

## Input conditions

| Condition | Evidence supplied | Purpose |
| --- | --- | --- |
| image_question | Diagram PNG and question | Primary visual evaluation |
| question_only | Question without diagram or graph | Linguistic shortcut diagnostic |
| graph_question | Neutral graph description and question | Reasoning with privileged structured evidence |

The [request contract](src/pidfactory/model_io.py) also carries the response schema and generation settings. Ground-truth answers, oracle IDs and source metadata are excluded from real model requests. Keep conditions separate in reporting.

## Execution

The standard CLI supports a deterministic mock adapter, a local llama.cpp adapter, and bounded OpenAI/Gemini image-question smoke adapters. Mock responses exercise the scoring contract and are never model measurements. Separate research runners support frozen-package experiments; follow their package-specific manifests and scoring instructions. Cloud calls require explicit `--allow-network --allow-spend --max-usd`, 1–3 explicit task IDs, `--no-pairs`, and a key from the ignored project `.env` file or process environment. The current cloud smoke adapters are limited to `gpt-4o-mini` and `gemini-2.5-flash-lite` with published per-token cost estimates; no retries are automatic.

```sh
uv run pidfactory evaluate --run runs/sample --provider mock --out runs/sample/evaluations/mock
uv run pidfactory report --run runs/sample
```

For real local inference, see [usage](docs/USAGE.md) and the [evaluation runbook](docs/handoff/EVALUATION_RUNBOOK.md).

Before paid inference, read the [small cloud VLM smoke guide](docs/CLOUD_VLM_SMOKE.md). It documents the image transfer, model IDs, pricing references, key setup and per-provider spend limit. Do not send proprietary plant drawings.

## Scoring

The [evaluation module](src/pidfactory/evaluate.py) records correct, incorrect, abstain, invalid response, request error, unscorable and not-run states. Scored accuracy uses correct plus incorrect as denominator. Attempted accuracy includes completed abstentions and malformed responses in its denominator. Always report coverage and excluded states alongside accuracy.

Some frozen research packages have separate strict exact-answer, semantic-token and response-format measures. Use the scorer tied to that package; do not combine incompatible scoring rules.

For matched pairs, relation accuracy tests whether the predicted answers follow the declared equal/different relation. Strict pair accuracy also requires both individual answers to be correct. A model that gives the same wrong answer twice has not passed strict consistency.

## Experimental controls

Freeze exact image and request hashes, model revision, preprocessing, prompt, sampling settings and output contract. Group related variants and report split overlap. Distinguish construction complexity from empirical difficulty and report the sample count of each capability group.

Record raw responses and failures with stable request IDs. Resume only against identical fingerprints; retry infrastructure errors separately. Keep hardware, cost and latency measurements attached to the relevant configuration.

Use capability-level scores, matched interventions, question-only controls and structured-evidence diagnostics to investigate failure modes. Small samples and overlapping splits do not justify stable rankings or real-world generalization claims.

See the [recorded experiments](docs/RESULTS.md) and [evidence handling protocol](docs/handoff/EVIDENCE.md).
