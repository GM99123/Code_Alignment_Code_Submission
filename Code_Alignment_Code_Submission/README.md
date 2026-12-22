# Code Understanding and Documentation Alignment Agent

**Reproducible research-code release — 26 October 2026.**

This package adapts `mini-swe-agent` (rather than implementing an LLM agent from scratch) to compare three deterministic retrieval policies for identifying documentation affected by Python-code changes. It contains **five historical GitHub co-change cases**, their pre-change repository snapshots, evaluator-only corrected document gold, and **45 archived Qwen2.5-Coder 7B agent trajectories**. The evaluation is an exploratory pilot, **not proof that generated edits are factually correct**.

## Quick verification without an AI model

Run these from the extracted folder:

```bash
python -m pip install pytest
python -m pytest -q tests
python Code_Alignment_Research_Agent_Final.py select --manifest manifest_portable.json --budget 6000 --out results/selection_verified.json
python Code_Alignment_Research_Agent_Final.py evaluate --manifest manifest_portable.json --gold evaluator_only/gold --out results/heldout_qwen7b
python Code_Alignment_Research_Agent_Final.py stats --out results/heldout_qwen7b
```

The evaluation/scoring commands use recorded trajectories and do not call any model. The CLI imports only the standard library on those paths (plus local modules).

## Run an agent experiment

Python 3.11 is recommended. Install the model-dependent requirements:

```bash
python -m pip install -r requirements.txt
# Install and start Ollama separately, pull qwen2.5-coder:7b, then:
python Code_Alignment_Research_Agent_Final.py run-protocol --manifest manifest_portable.json --gold evaluator_only/gold --out results/new_experiment --model ollama/qwen2.5-coder:7b --budget 6000 --repetitions 3 --step-limit 10 --wall-time-limit 600
```

For any new experiment, choose a **new** output folder. Never overwrite the original archived logs. A backend/model is required for this step; installing Ollama and fetching its weights requires internet access. `DocCtl` is a restricted agent interface, **not an operating-system security boundary**; do not use it as a hardened sandbox for untrusted code.

## Restore benchmark snapshots into a new workspace folder

The `benchmark/inputs/*.tar.gz` files were *repackaged from the original verified extracted pre-change snapshots*, not the exact source archive bytes. Their new archive hashes are in `benchmark/benchmark_manifest.json`. The source-doc and gold-doc SHA-256 hashes are retained unchanged.

```bash
python Code_Alignment_Research_Agent_Final.py restore --manifest benchmark/benchmark_manifest.json --inputs benchmark/inputs --workspaces /tmp/docalign_restored
python Code_Alignment_Research_Agent_Final.py audit --manifest benchmark/benchmark_manifest.json --inputs benchmark/inputs --workspaces /tmp/docalign_restored --gold evaluator_only/gold --out /tmp/docalign_audit.json
```

Only the evaluator commands should use `evaluator_only/gold`. Never place it inside an agent's workspace/sandbox or selected-evidence text. Benchmark annotations are also evaluator-only.

## Files

- `Code_Alignment_Research_Agent_Final.py`, `docalign/` — executable research harness and mini-SWE-agent adapter.
- `manifest_portable.json`, `workspaces/` — portable pre-change snapshots and case definitions.
- `benchmark/inputs/` — tar archives for independent restore checks.
- `evaluator_only/gold/` — historical maintainer updates (hidden during agent runs).
- `results/heldout_qwen7b/` — original 45 real local-model run records and scoring; do not treat archived macOS machine paths in JSON logs as valid paths here.
- `tests/` — harness, portability and archive integrity tests.
- `results/evaluation_forms/` — blank reviewer rubric; factual correctness has **not** been independently scored.
- `development_archive/` — original warm-up case records (not pooled with the 45 held-out runs).
- `research/references/` — bibliographic validation files from the source research work.
- `tools/collect_repositories.py` — GitHub API repository-candidate crawler. It can produce 100–200 candidates, but its output was not executed or invented for this package.
- `EXPERIMENT_PROTOCOL.md`, `CASE_REVIEW.md` — methodology, timeline qualification and failure interpretation.

## Evidence boundaries

45 trajectories are recorded; only 10 runs ended in a normal submission, six runs touched the affected documentation path, and none exactly reconstructed the historical correction. Affected-document F1 was 0 (baseline) and 0.20 (lexical and dependency). The two retrieval strategies selected identical evidence for these five cases.  **No blinded human factual evaluation exists.** A freeze-timestamp inconsistency also affects the historical claim of prospectively frozen settings: refer to `CASE_REVIEW.md` and `EXPERIMENT_PROTOCOL.md`.

## Candidate-collection script (network required)

```bash
python tools/collect_repositories.py --count 150 --language Python --min-stars 100 --output benchmark/repository_candidates.csv
```

The script uses GitHub REST Search and can use a GitHub token supplied via `GITHUB_TOKEN` environment variable. The resulting CSV is only candidate metadata. Mining and manually validating suitable code/documentation co-change commits remains separate work.
