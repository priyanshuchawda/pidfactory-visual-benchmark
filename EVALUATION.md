# Evaluation protocol — fair VLM comparison, leakage control, model diagnostics and cost

[Documentation home](docs/README.md) · [Product vision](docs/VISION.md)

> This document defines design and acceptance contracts, including proposed capabilities. For demonstrated behavior, use the current source and [research evidence](docs/RESULTS.md); do not interpret every specification as implemented.

## 1. What is being evaluated

**Primary endpoint:** visual understanding of valid synthetic P&ID diagrams under clearly documented image dimensions, conventions and question programs. Never market this as certification for real plant safety, operational decision-making or full engineering competence.

**Conditions:**
- Primary **image-only**: task image + question, no source graph/answer/solution/seed.
- Text-only control: question with NO image. Assess linguistic priors/leakage, not primary accuracy.
- Privileged graph-text diagnostic: the correct graph representation supplied to model. This isolates downstream reasoning under ideal evidence, but it is **not** an image benchmark result.
- Paired layout and counterfactual conditions: measure invariance/sensitivity.
- Optional adaptive stress track: new tasks target observed weaknesses; separate dataset and metrics. Keep adaptive results separate from fixed benchmark results.

## 2. Model adapter contract

Every provider adapter implements an interface similar to:

```
answer(image_path, question, response_schema, generation_settings)
 -> {raw_response, parsed_answer, status, model, model_version,
     latency_ms, billed_units_if_reported, token_usage, estimated_cost_if_known}
```

- Default adapter **mock/offline**, clearly marked as fake and deterministic. It must be useful to exercise every scoring branch.
- Optional OpenAI/Gemini/Anthropic official SDK adapters only if available and user opts into network+spend. Recheck current SDK docs/models as of execution date.
- Record image quality/detail settings and actual resampling behavior per provider. Different API models use different image preprocessing; don't assume same internal pixel handling.
- Providers receive same task and normalized equivalent instructions; do not give one model extra structure or a privileged answer.
- Use low randomness (e.g. temperature 0 where API permits) with recorded sampling settings. Note nondeterminism may remain; repeat limited samples if measuring stability.
- Cache by stable content hash: provider, model/version, prompt version, image hash, question hash and generation parameters. Never reuse cache across different image bytes.

### M19 local VLM direction and current baseline

M19.1 verified an offline Qwen3-VL-2B-Instruct Q4_K_M run on the owner's Intel
Iris Xe through llama.cpp Vulkan. Its three-question smoke result is recorded in
`docs/LOCAL_VLM_EVALUATION.md`; it is not a population-level capability estimate.
The M19.2 comparison protocol freezes nine main questions (one per family) and
two pair variants in `docs/evidence/m19_2/frozen_comparison.json` before new
model outputs are examined. That selection is a small development comparison,
not a holdout leaderboard.

Local adapters implement the provider-neutral `ModelProvider` boundary. The
request contains only validated PNG bytes, question, answer schema and
generation settings. Evaluation outputs are written incrementally and can be
resumed only when model provenance, image hashes, question/prompt/schema,
pair selection and generation settings exactly match the frozen manifest.
`not_run`, request errors, abstentions, invalid responses and incorrect answers
remain separate scoring states. Model revisions, weight/projector quantization
and file hashes must be explicit for every local model; do not carry provenance
defaults from a different model.

GPU evidence must distinguish requested device, enumerated device, offloaded
language-model layers, multimodal backend, GPU activity, and CPU/shared-memory
work. Layer offload or GPU enumeration alone does not prove every inference
operation executed on the GPU. Model rankings and published general benchmark
numbers are hypotheses, not PIDFactory results.

Keep the provider boundary offline by default and send only the validated PNG
bytes, question, response schema, and generation settings. Do not transmit
graphs, oracle programs, source metadata, or answer keys. Do not make paid API
calls as part of this local evaluation path.

## 3. Prompt contract for model-under-test

```text
You are answering a question about the provided engineering diagram.
Use only the image and the question. The drawing is synthetic for evaluation.
If the required visual information is not legible or available, respond with ABSTAIN.
Return one JSON object: {"answer": ..., "confidence": null}.
Question: <question>
```

Ensure API-specific structured output support is actually available before enforcing it. Parser must distinguish refusals/abstentions/errors from negative answers. Prompts must not include `task_id`, answer, solution, oracle trace, graph, hidden pattern selection or reference line geometry.

## 4. Scoring states

`correct`, `incorrect`, `abstain`, `invalid_response`, `request_error`, `unscorable`, optionally `not_run`. Errors due to quota/provider outage are NOT model reasoning errors; report denominator clearly.

- Exact typed reference for Boolean, integer and tag.
- Stable normalization for case/whitespace and defined tag punctuation, not fuzzy substring scoring.
- For unordered tag sets, exact set equality; for paths, exact ordered canonicalized sequence.
- For accepted synonyms use explicitly declared equivalence mapping before evaluation.
- Keep unscorable or validator-failed tasks OUT of scored set, with reject counts separately.

## 5. Metrics (with correct interpretation)

- Overall exact-match accuracy on *valid, scored* tasks.
- Macro-average per question family to avoid category imbalance; micro-average across task instances also reported.
- Accuracy per diagram (grouping correlated questions), per difficulty vector/factor, answer class, graph pattern and display style.
- Pair metrics: both-correct rate, answer-flip sensitivity for counterfactual pairs, answer invariance for layout-only pairs. Report counts.
- Calibration/confidence only if response format/provider yields meaningful comparable values; otherwise omit.
- Abstention, invalid response and API error rates separately.
- Model-to-model paired difference on identical benchmark tasks; report uncertainty. Prefer diagram-cluster bootstrap confidence intervals instead of incorrectly assuming all questions are independent.
- Throughput (accepted tasks/s), validation reject rate, generation time/image, average tokens, image input usage, provider latency and cost per valid scored item.
- Show error taxonomy samples (wrong tag, missed junction, crossed signal/process edge, path tracing failure, unrecognized legend) based on traceable evidence, NOT subjective invented causes.

## 6. Pre-registration, fairness and anti-cherry-picking

- Freeze seed/config and holdout tasks BEFORE looking at target model results. Report `manifest.json` hash and timestamp separately from canonical content.
- Compare models on the same validated images/questions under equivalent context (same image and question, appropriate image settings documented).
- Include easy, medium, difficult questions and positive/negative cases. Include successes as well as failures; do not quietly filter out correct model responses.
- If adapting to model performance, use separate stress-test results; do not put adaptive results into a common raw accuracy leaderboard without calibration.
- Avoid repeated prompt tweaking on the holdout set; log changes and maintain separate dev/holdout splits.

## 7. Budget and privacy controls

- `--allow-network` and `--allow-spend` **both** required for live API calls, plus hard `--max-usd` (or analogous currency) cap. Default `max_usd=0`, offline.
- Estimate cost conservatively from current public provider docs and observed usage; API cost differs by image size/detail. Never hard-code or promise static price from research.
- Stop before new requests if estimated next call would exceed remaining cap; log uncertainty, retries/backoffs, throttling.
- Batch mode may reduce cost for supported providers, but delayed batch jobs are optional, not demo dependency.
- No credentials in logs or manifest; `.env` ignored by git, `.env.example` placeholders only.
- Do not export private user images or connected customer diagrams; all core examples synthetic.

## 8. Report contract

- `report/index.html`: generated locally from saved evaluation artifacts; no running server required.
- Explain domain significance, exact tested capabilities, diagram quality/validation, generation diversity, sample figures, actual model scores, limitations, cost and reproducibility.
- Label mock results in every table and headline. If zero live models were evaluated, clearly state **"No real multimodal models were evaluated in this run."**
- Export `metrics.json`, `metrics.csv`, `failures.jsonl`, and selected images with task+oracle trace (without leaking answers to an actual model query).
- Include a traceable demo showing scoring separates wrong and right responses on the same task.

## 9. Example research questions (do not predeclare results)

- Does model accuracy decrease as graph hops increase when visual clutter is held approximately constant?
- Does adding nonconnected line crossings degrade topology accuracy?
- Are model errors more related to tag extraction or graph reasoning?
- Does equivalent alternative layout change accuracy on identical process semantics?
- Which differences between structured-graph and image-only results suggest perception failures?
- At what difficulty settings do models shift from high to low accuracy (if measured)?

All outcomes require actual experiment logs. Do not invent findings because research literature suggests a trend.

### Controlled local input conditions

The local adapter supports versioned `image_question`, `question_only`, and
optional `graph_question` conditions for matched diagnosis. The primary visual
condition sends the validated PNG and question. The question-only condition
sends the same question and schema without any image payload. The graph
condition is privileged diagnosis and is excluded from image-benchmark scores.
Input condition and condition-specific payload hashes are frozen and checked
during resume. See `docs/VISUAL_REASONING_ANALYSIS.md` for the M19.3 protocol and
shortcut audit; model results are reported only after actual inference.
