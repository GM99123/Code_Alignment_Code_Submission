# EXPERIMENT_PROTOCOL.md — frozen protocol for the held-out comparison

**Independent variable:** context-selection strategy ∈ {baseline, lexical, dependency}. Everything else is held constant and logged in `results/<protocol>/frozen_settings.json` (hashes of system/instance templates and task text; model name; temperature 0; max_tokens; step limit; wall-time limit; budget; repetitions).

**Evidence visibility (controlled-access methodological design):** the agent sees **only** the strategy-selected evidence (`evidence.txt`) and may edit **only** the documentation files that appear in that evidence. It has no repository search, no shell, no network and no Git. This makes the selected evidence the sole channel through which strategies differ. Consequence: if a strategy does not place the affected document inside the budget, the agent cannot fix it, which is exactly the failure the independent variable is meant to expose (`gold_doc_in_context` is logged per run).

**Agent interface:** mini-SWE-agent 2.4.6 `DefaultAgent` with `LitellmTextbasedModel` (one ```mswea_bash_command``` block per turn) and the custom `docalign.agent.DocCtlEnvironment` (no subprocess; `docctl` only; exact-text, line-range and insert edits with multi-line payloads; `diff`; `submit 'rationale'`). Termination: `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`, step limit, wall-time limit, or three consecutive format errors.

**Budget:** estimated tokens = UTF-8 bytes/4 (a budget proxy only). Default 6000 for the held-out protocol; the dry-run report `results/selection_dry_run_*.json` records where the affected document ranks and whether it fits for each strategy and budget. Actual prompt/completion tokens are read from the LiteLLM/Ollama `usage` fields in each trajectory.

**Design:** 5 cases × 3 strategies × 3 repetitions = 45 target runs. Repetitions outermost; within each (case, repetition) the strategy order is a Latin-square rotation. Every run starts from a pristine sandbox rebuilt from the restored workspace. Failures (format errors, limits, worker crashes) stay in the denominators (`status != ok`).

**Development vs held-out / chronology qualification:** deterministic smoke and warm-up runs were used for implementation debugging. Archived held-out runs began at 07:30 UTC on 26 October 2026, whereas the `frozen_settings.json` file was created at 08:59 UTC on that date. Consequently, the original assertion that protocol settings were timestamp-frozen *before every held-out run* is not independently supported. Original runs are preserved; this release uses immutable resume-setting checks and explicitly describes the study as exploratory.

**Scoring (evaluator-only, `docalign.evaluate`):** primary = affected-document file precision/recall/F1 over documents whose content changed; secondary = exact gold match (strict proxy), changed-line P/R/F1 and token-F1 against the historical correction, collateral edited lines in non-target docs, context recall (gold doc in evidence, truncated or not), prompt/completion tokens, agent steps, runtime, docctl edit failures. Human factual review (0–3 rubric) is `NOT_REVIEWED` unless forms in `results/evaluation_forms/` are filled by a named reviewer.

**Statistics:** per-case tables and distributions; paired case-level differences with a case-clustered bootstrap 95 % interval (5 cases → exploratory); wins/losses/ties by case; all-attempt and successful-only summaries.

**Model/provider:** `ollama/qwen2.5-coder:7b` on localhost (Ollama), temperature 0, if available on the host; otherwise recorded as BLOCKED.

## Development log (changes recorded; timing relative to first held-out run requires independent verification)
1. Retrieval: whole changed-code files consumed the entire budget → bounded excerpts (≤20 % per file, ≤40 % total); ranked pool restricted to documentation files; unnormalised overlap replaced by BM25 (length-normalised); dependency cues made length-independent.
2. Model class: native tool calls replaced by the text-based action parser (one fenced command per turn).
3. Ollama context window set explicitly to 12 288 tokens (the 4 096 default silently truncates the prompt).
4. Evidence bundle placed directly in the first user message (it is the budgeted context); `docctl evidence` kept for re-reading.
5. `docctl` errors made actionable (non-unique OLD text lists matching lines and points to line-range replacement); a repeated-command guard added (any command issued a third time returns an instruction to change approach).
6. Step limit 10 and wall-time limit 600 s per run adopted from warm-up timings (≈60 s per model call at ~10k prompt tokens on the 8 GB host). These values are frozen for the held-out protocol.
Development runs are stored under `results/dev_warmup*/` and are never pooled with held-out results.
