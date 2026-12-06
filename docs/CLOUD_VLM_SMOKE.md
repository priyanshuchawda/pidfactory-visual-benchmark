# Small cloud VLM smoke evaluation

This is a development smoke test, not a leaderboard. It sends three validated synthetic diagram images and their questions to each selected provider, once per image, in independent requests. The output directories and frozen request manifests stay under ignored `runs/`.

## Provider settings

| Provider | Model | Endpoint | Input/output list price used for estimates |
| --- | --- | --- | --- |
| OpenAI | `gpt-4o-mini` | Responses API | $0.15 / $0.60 per million tokens |
| Google | `gemini-2.5-flash-lite` | Gemini `generateContent` | $0.10 / $0.40 per million tokens |

OpenAI receives the original PNG bytes as a high-detail data URL and uses strict JSON Schema output. The request sets `store: false`. Gemini receives inline PNG bytes, requests JSON MIME output, and the local parser strictly accepts only the expected JSON object. Neither adapter resizes the image client-side. Provider-side image tokenization and any provider preprocessing are not visible to PIDFactory; usage counts and provider-returned usage metadata are recorded where present. Pricing can change; recheck [OpenAI pricing](https://developers.openai.com/api/docs/pricing), [GPT-4o mini model support](https://developers.openai.com/api/docs/models/compare?model=gpt-4o-mini), and [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing) before each paid run.

The software preflight reserves up to **$0.05 per task**. With at most three tasks, each provider run must use `--max-usd 0.15`. Running both providers sequentially has a combined preflight ceiling of **$0.30**. This is a PIDFactory request-budget guard, not an account-level billing limit; check provider billing limits separately. The smoke adapters do not retry automatically. A request failure stops that CLI run.

## Key setup

Copy `.env.example` to `.env` and add `OPENAI_API_KEY` and `GEMINI_API_KEY` (or `GOOGLE_API_KEY`). `.env` is ignored by Git. The CLI loads those variables without printing them; inherited process environment values take precedence. Never paste keys into commands, task records, issue reports or Git.

## Frozen local smoke sample

A fresh three-task sample has been generated and validated locally at `runs/cloud_smoke_source_20261206/`. Its saved-byte verifier passed for all three tasks and three pair variants; the source manifest SHA-256 is `223ebb9700abd6b7c583ba660548a1cb5b5cb2e33597a81081d85f079f001519`. The selected task IDs were frozen before any cloud response in the ignored file `runs/cloud_smoke_selection_20261206.json`.

The sample contains one crossing question and two path questions. It does not cover tag recognition or instrumentation/control, so results will be a narrow connectivity smoke check. The three full-resolution PNGs were visually inspected. Historical M14 did not pass the current saved-byte verifier and is not used for this run.

To recreate a local source run if these ignored artifacts are missing, use the committed config, then validate the output and confirm the resulting task IDs and hashes match the local freeze before sending anything:

```powershell
uv run pidfactory generate --config examples/diagnostic_v3.yaml --seed 921206 `
  --count 3 --max-attempts 120 --no-balance-families `
  --image-profile benchmark_clean --out runs/cloud_smoke_source_20261206
uv run pidfactory validate --run runs/cloud_smoke_source_20261206
```

The selected IDs are:

- `t-e7578e084505d650` — crossing
- `t-07f81eca1bb04d3d` — path reachability
- `t-5d637c352223d9fd` — path segment count

The evaluation command writes its provider-specific `frozen_inputs.json` before sending a request. Keep the same source run, task IDs, prompt and generation settings across both providers. Use a new output directory per provider. Do not enable pairs for this smoke run.

## Run both providers sequentially

The CLI rejects implicit selections, more than three tasks and paired requests for cloud providers.

```powershell
uv run pidfactory evaluate --run runs/cloud_smoke_source_20261206 --provider openai `
  --model gpt-4o-mini --task-id t-e7578e084505d650 `
  --task-id t-07f81eca1bb04d3d --task-id t-5d637c352223d9fd `
  --no-pairs --allow-network --allow-spend --max-usd 0.15 `
  --total-timeout-seconds 600 --out runs/cloud_smoke_openai

uv run pidfactory evaluate --run runs/cloud_smoke_source_20261206 --provider gemini `
  --model gemini-2.5-flash-lite --task-id t-e7578e084505d650 `
  --task-id t-07f81eca1bb04d3d --task-id t-5d637c352223d9fd `
  --no-pairs --allow-network --allow-spend --max-usd 0.15 `
  --total-timeout-seconds 600 --out runs/cloud_smoke_gemini
```

Inspect `metrics.json`, `frozen_inputs.json`, `responses.jsonl` and `failures.jsonl`. Report actual predictions, request errors, abstentions, exact/scored denominators, token usage, latency and estimated cost. A three-image smoke sample is too small for a reliable ranking or a general model-capability claim.

## Data and security boundaries

Only validated image bytes, the question, response-format instructions and generation settings are model-facing. Task IDs, answer keys, graph records, oracle programs, witness paths and private provenance are excluded. Provider raw text is persisted locally in ignored run outputs. API keys are held in process memory only and omitted from requests except the appropriate authentication header. Images and questions are transmitted to the named provider; use synthetic PIDFactory drawings only. Google's published Gemini pricing page states that free-tier prompts may be used to improve products, while paid-tier prompts are not; confirm your account's applicable tier and data terms before calling Gemini.
